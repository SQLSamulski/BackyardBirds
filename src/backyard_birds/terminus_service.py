"""Foreground OG collector/scheduler; Terminus remains the device's existing BYOS server."""

import json
import os
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backyard_birds.birdnet import BirdNETClient, base_url
from backyard_birds.cache import SnapshotCache
from backyard_birds.frame_server import FrameServer
from backyard_birds.illustrations import IllustrationCatalog, digest, write_json
from backyard_birds.missing_art import ensure_engraving
from backyard_birds.og_refresh import current_frames, refresh_plan
from backyard_birds.refresh_schedule import apply_schedule, validate_schedule
from backyard_birds.selection import SelectionPolicy
from backyard_birds.sync import sync
from backyard_birds.terminus import TerminusAuthError, TerminusClient, TerminusError, local_origin

INTERVALS = {"poll_seconds": (60, 3600, 60), "rotation_seconds": (60, 3600, 300),
             "latest_hold_seconds": (60, 3600, 300), "min_publish_seconds": (60, 3600, 60),
             "max_source_age_seconds": (60, 3600, 300)}


def load_config(path: Path) -> dict:
    config = json.loads(path.read_text("utf-8"))
    if type(config.get("enabled")) is not bool:
        raise ValueError("Terminus config requires an explicit enabled boolean")
    config["refresh_schedule"] = validate_schedule(
        config.get("refresh_schedule", {"enabled": False}))
    for key in ("terminus_url", "image_origin", "birdnet_url"):
        config[key] = local_origin(config[key])
    if config.get("birdnet_public_url") is not None:
        config["birdnet_public_url"] = base_url(config["birdnet_public_url"])
    device_id = config.get("device_id")
    if device_id is not None and (type(device_id) is not int or device_id <= 0):
        raise ValueError("device_id must be a positive integer or null for unique OG discovery")
    for key, (low, high, default) in INTERVALS.items():
        value = config.setdefault(key, default)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Invalid {key} interval")
    config.setdefault("listen_host", "127.0.0.1")
    if config["listen_host"] != "0.0.0.0":
        local_origin(f"http://{config['listen_host']}")
    config.setdefault("listen_port", 8765)
    if type(config["listen_port"]) is not int or not 1024 <= config["listen_port"] <= 65535:
        raise ValueError("Use a nonprivileged image-server port")
    for key in ("credentials_file", "illustration_job", "illustration_key_file", "budget_ledger",
                "ha_token_file"):
        config[key] = (path.parent / config[key]).resolve() if config.get(key) else None
    if not config["credentials_file"]:
        raise ValueError("Configure a local Terminus credentials_file")
    return config


@contextmanager
def run_lock(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "terminus.lock"
    if os.name == "posix":
        import fcntl

        descriptor = os.open(directory, os.O_RDONLY)
        try:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise FileExistsError("Another worker owns this state directory") from exc
            path.write_text("OG refresh is active.\n", encoding="utf-8")
            try:
                yield
            finally:
                path.unlink(missing_ok=True)
        finally:
            os.close(descriptor)
    else:
        with path.open("x", encoding="utf-8") as stream:
            stream.write("OG refresh is active. Verify the process is stopped before removal.\n")
        try:
            yield
        finally:
            path.unlink()


def load_state(directory: Path) -> dict:
    path = directory / "terminus.json"
    state = json.loads(path.read_text("utf-8")) if path.exists() else {"schema": 1}
    if state.get("schema") != 1:
        raise ValueError("Unsupported Terminus state")
    return state


def tick(config: dict, directory: Path, state_dir: Path, *, now: datetime,
         client: TerminusClient | None = None, execute: bool = False) -> dict:
    if not config["enabled"]:
        return {"state": "disabled"}
    status, frames = current_frames(directory, now, config["max_source_age_seconds"])
    state = load_state(state_dir)
    resources = state.setdefault("resources", {})
    if resources.get("server") not in {None, config["terminus_url"]} or (
            config.get("device_id") is not None and resources.get("device_id") not in
            {None, config["device_id"]}):
        raise ValueError("Terminus state is bound to a different target")
    target = config.get("device_id") or resources.get("device_id")
    device = client.device(target) if client else None
    device_rate = device["refresh_rate"] if device else 300
    plan = refresh_plan(status, state.get("schedule", {}), now, **{
        key: config[key] for key in ("rotation_seconds", "latest_hold_seconds", "poll_seconds",
                                    "min_publish_seconds")}, device_refresh_seconds=device_rate)
    report = {"state": "dry_run" if not execute else plan["reason"], "screen": plan["screen"],
              "reason": plan["reason"], "physical_refresh_verified": False}
    if not execute or plan["screen"] is None:
        return report
    if client is None:
        raise ValueError("Executing Terminus delivery requires an authenticated client")

    def persist():
        write_json(state_dir / "terminus.json", state)

    data = frames[plan["screen"]]
    schedule = state.setdefault("schedule", {})
    if schedule.get("image_sha256") == digest(data):
        state["schedule"] = plan["next_state"]
        persist()
        return report | {"state": "unchanged"}
    spool = state_dir / "frames"
    spool.mkdir(parents=True, exist_ok=True)
    frame = spool / f"{digest(data)}.png"
    if not frame.exists():
        temporary = frame.with_suffix(".tmp")
        temporary.write_bytes(data)
        temporary.replace(frame)
    # Persist the attempt before network effects; source/Terminus failures cannot advance rotation.
    schedule["attempted_at"] = now.isoformat()
    persist()
    try:
        outcome = client.handoff(data, f"{config['image_origin']}/frames/{frame.name}",
                                 resources, persist, device_id=device["id"])
    except (TerminusError, OSError, KeyError, TypeError):
        schedule["retry_after"] = (now+timedelta(seconds=max(
            300, config["min_publish_seconds"]))).isoformat()
        persist()
        raise
    state["schedule"] = plan["next_state"] | {"attempted_at": now.isoformat()}
    persist()
    # Own immutable spool only; Terminus has already verified/cached the selected frame.
    old = sorted(spool.glob("*.png"), key=lambda path: path.stat().st_mtime, reverse=True)[32:]
    for path in old:
        if path.name != frame.name and path.resolve().parent == spool.resolve():
            path.unlink(missing_ok=True)
    return report | {"state": outcome}


def collect(config: dict, data_dir: Path, render_dir: Path) -> bool:
    art_paths = [config.get(key) for key in ("illustration_job", "illustration_key_file",
                                             "budget_ledger")]
    client = BirdNETClient(config["birdnet_url"], config.get("birdnet_public_url"))
    if not any(art_paths):
        return sync(client, SnapshotCache(data_dir), render_dir, policy=SelectionPolicy())
    if not all(art_paths):
        raise ValueError("Live collection needs the existing enabled art job/key/shared ledger")
    job = json.loads(config["illustration_job"].read_text("utf-8"))
    key = config["illustration_key_file"].read_text("utf-8").strip()
    catalog = IllustrationCatalog(data_dir / "illustrations")

    def prepare(name):
        return ensure_engraving(name, catalog, job, key=key, ledger_path=config["budget_ledger"])

    return sync(client, SnapshotCache(data_dir), render_dir, policy=SelectionPolicy(),
                prepare_artwork=prepare)


def run(config: dict, data_dir: Path, render_dir: Path, state_dir: Path, *,
        execute: bool = False, once: bool = False, reconnect: bool = False,
        controls=None) -> None:
    if not execute or not config["enabled"]:
        print(json.dumps(tick(config, render_dir, state_dir, now=datetime.now(UTC))))
        return
    with run_lock(state_dir):
        if load_state(state_dir).get("resources", {}).get("restored") and not reconnect:
            raise TerminusError("Delivery is suspended after restore; use --reconnect explicitly")
        if reconnect:
            state = load_state(state_dir)
            state.get("resources", {}).pop("restored", None)
            write_json(state_dir / "terminus.json", state)
        api = TerminusClient(config["terminus_url"], config["credentials_file"])
        try:
            # Authenticate/validate before starting a collector, listener or account mutation.
            known = load_state(state_dir).get("resources", {}).get("device_id")
            api.device(config.get("device_id") or known)
            ha_token_file = config.get("ha_token_file")
            ha_token = ha_token_file.read_text("utf-8").strip() if ha_token_file else None
            if ha_token is not None and (len(ha_token) < 24 or len(ha_token) > 256
                                         or any(ch.isspace() for ch in ha_token)):
                raise ValueError("Invalid HA read-token file")
            with FrameServer(state_dir / "frames", config["listen_host"], config["listen_port"],
                             ha_json=render_dir / "ha-summary.json",
                             ha_token=ha_token):
                while True:
                    started = time.monotonic()
                    overrides = controls() if controls else {}
                    active = config | {key: overrides[key] for key in INTERVALS if key in overrides}
                    try:
                        if overrides.get("paused"):
                            report = {"state": "paused", "retained_last_good": True}
                        else:
                            wake = apply_schedule(active, load_state(state_dir), state_dir,
                                                  api, datetime.now(UTC))
                            fresh = collect(active, data_dir, render_dir)
                            report = (tick(active, render_dir, state_dir, now=datetime.now(UTC),
                                           client=api, execute=True) if fresh else
                                      {"state": "source_stale", "retained_last_good": True})
                            if wake:
                                report["device_refresh"] = wake
                    except TerminusAuthError:
                        write_json(state_dir / "health.json", {
                            "state": "authentication_required", "retained_last_good": True,
                            "checked_at": datetime.now(UTC).isoformat()})
                        raise
                    except (OSError, ValueError, KeyError, TypeError) as exc:
                        # Never echo remote bodies, credentials or raw device records.
                        report = {"state": "failed", "retained_last_good": True,
                                  "detail": str(exc) if isinstance(exc, TerminusError) else
                                  "Local source/render validation failed"}
                    write_json(state_dir / "health.json", report | {
                        "checked_at": datetime.now(UTC).isoformat()})
                    print(json.dumps(report), flush=True)
                    if once:
                        if report["state"] in {"failed", "source_stale"}:
                            raise SystemExit(1)
                        break
                    time.sleep(max(0, active["poll_seconds"]-(time.monotonic()-started)))
        finally:
            api.close()
