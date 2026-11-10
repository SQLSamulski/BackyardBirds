"""Pure OG observation-priority/idle rotation policy and completed-manifest validation."""

import json
from datetime import datetime, timedelta
from pathlib import Path

from backyard_birds.birdnet import utc_instant
from backyard_birds.illustrations import digest
from backyard_birds.publisher import prepare


def current_frames(directory: Path, now: datetime, max_age: int = 300) -> tuple[dict, dict]:
    status = json.loads((directory / "status.json").read_text("utf-8"))
    if "latest_observation" not in status:
        raise ValueError("Resync: OG refresh requires latest-observation metadata")
    count = status.get("activity_pages")
    if type(count) is not int or not 1 <= count <= 10000:
        raise ValueError("Invalid Activity page count")
    expected = ["backyard", "activity", *(f"activity_{i}" for i in range(2, count+1)),
                "field_guide"]
    if status.get("playlist") != expected or set(status.get("images", {})) != set(expected):
        raise ValueError("Use only the complete current OG playlist")
    if not -timedelta(minutes=5) <= now-utc_instant(status["as_of"]) <= timedelta(seconds=max_age):
        raise ValueError("Source is not fresh enough for automatic OG refresh")
    latest = status["latest_observation"]
    if latest is not None:
        if type(latest.get("id")) is not int:
            raise ValueError("Latest observation needs a numeric event ID")
        stamp = utc_instant(latest["timestamp"])
        end = utc_instant(status["as_of"])
        if not end-timedelta(hours=24) <= stamp < end:
            raise ValueError("Latest observation is outside the source window")
    frames = prepare(directory, tuple(expected), now)
    # Re-read after all image validation: a concurrent sync must not mix manifests.
    if json.loads((directory / "status.json").read_text("utf-8")) != status:
        raise ValueError("Sync changed during validation; try the completed manifest again")
    return status, frames


def refresh_plan(status: dict, state: dict, now: datetime, *, rotation_seconds: int = 300,
                 latest_hold_seconds: int = 300, poll_seconds: int = 60,
                 min_publish_seconds: int = 60, device_refresh_seconds: int = 300) -> dict:
    """Commit returned state only after verified Terminus acceptance, never on failure.

    Every newly observed event prioritizes Backyard, including another clip of the same bird.
    A busy stream can therefore hold Backyard; quiet time rotates Activity pages/Field Guide.
    Intervals cover at least a device wake plus one collector poll, without claiming display ACK.
    """
    if now.tzinfo is None or min(rotation_seconds, latest_hold_seconds, poll_seconds,
                                 min_publish_seconds, device_refresh_seconds) <= 0:
        raise ValueError("OG refresh needs an aware clock and positive intervals")
    latest = status["latest_observation"]
    seen = state.get("observed")
    new = latest is not None and (seen is None or (
        utc_instant(latest["timestamp"]), latest["id"]) > (
            utc_instant(seen["timestamp"]), seen["id"]))
    last_sent = utc_instant(state["sent_at"]) if state.get("sent_at") else None
    attempted = utc_instant(state["attempted_at"]) if state.get("attempted_at") else None
    gate = max(t for t in (last_sent, attempted) if t is not None) if (
        last_sent or attempted) else None
    retry_after = utc_instant(state["retry_after"]) if state.get("retry_after") else None
    if (gate and now < gate+timedelta(seconds=min_publish_seconds)) or (
            retry_after and now < retry_after):
        return {"screen": None, "reason": "cooldown", "next_state": state}
    hold = max(latest_hold_seconds, device_refresh_seconds+poll_seconds)
    rotation = max(rotation_seconds, device_refresh_seconds+poll_seconds)
    next_state = dict(state)
    if new:
        screen, reason = "backyard", "new_observation"
        next_state.update(observed=latest, priority_until=(now+timedelta(seconds=hold)).isoformat())
    elif state.get("priority_until") and now < utc_instant(state["priority_until"]):
        return {"screen": None, "reason": "latest_hold", "next_state": state}
    else:
        idle = [screen for screen in status["playlist"] if screen != "backyard"]
        if last_sent and state.get("screen") in status["playlist"] and now < (
                last_sent+timedelta(seconds=rotation)):
            return {"screen": None, "reason": "rotation_wait", "next_state": state}
        previous = state.get("idle_cursor")
        index = (idle.index(previous)+1) % len(idle) if previous in idle else 0
        screen, reason = idle[index], "idle_rotation"
        next_state["idle_cursor"] = screen
    next_state.update(screen=screen, sent_at=now.isoformat(),
                      image_sha256=status["images"][screen])
    next_state.pop("retry_after", None)
    return {"screen": screen, "reason": reason, "next_state": next_state,
            "effective_hold_seconds": hold, "effective_rotation_seconds": rotation}


def pixel_digest(data: bytes) -> str:
    import io

    from PIL import Image

    from backyard_birds.profiles import validate_output

    with Image.open(io.BytesIO(data)) as image:
        if image.format != "PNG":
            raise ValueError("Terminus handoff requires PNG")
        validate_output(image, "trmnl_og")
        return digest(image.tobytes())
