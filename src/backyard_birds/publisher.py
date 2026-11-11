"""Opt-in OG image delivery; no account changes, timers, retries or image hosting."""

import hashlib
import io
import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from PIL import Image

from backyard_birds.birdnet import utc_instant
from backyard_birds.config import SCREEN_NAMES
from backyard_birds.profiles import validate_output


def load_config(path: Path) -> dict:
    value = json.loads(path.read_text("utf-8"))
    if not isinstance(value, dict) or type(value.get("enabled")) is not bool:
        raise ValueError("Delivery configuration needs an explicit enabled boolean")
    hooks = value.get("webhooks", {})
    if not isinstance(hooks, dict) or set(hooks) - set(SCREEN_NAMES):
        raise ValueError("Unknown OG screen in delivery configuration")
    for url in hooks.values():
        if not isinstance(url, str):
            raise ValueError("Webhook URLs must be strings")
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or parsed.hostname not in {"trmnl.com", "usetrmnl.com"}
                or parsed.port not in {None, 443} or parsed.username or parsed.password
                or parsed.fragment or not parsed.path.strip("/")):
            raise ValueError("Use the private HTTPS Webhook Image URL from TRMNL")
    if value["enabled"] and not hooks:
        raise ValueError("Enabled delivery requires at least one webhook")
    if len(set(hooks.values())) != len(hooks):
        raise ValueError("Each screen needs a separate Webhook Image plugin instance")
    return value


def prepare(directory: Path, screens: tuple[str, ...], now: datetime) -> dict[str, bytes]:
    """Require a complete, fresh sync manifest; never publish an arbitrary/stale PNG."""
    status = json.loads((directory / "status.json").read_text("utf-8"))
    age = now - utc_instant(status["as_of"])
    if (status["state"] != "fresh" or status.get("artwork") == "unavailable"
            or not -timedelta(minutes=5) <= age <= timedelta(hours=1)):
        raise ValueError("Run a fresh BirdNET sync before publishing")
    result = {}
    for screen in screens:
        data = (directory / f"{screen}.png").read_bytes()
        if len(data) > 1_000_000:
            raise ValueError("Image exceeds TRMNL's one-megabyte limit")
        with Image.open(io.BytesIO(data)) as image:
            if image.format != "PNG":
                raise ValueError("Delivery requires a PNG")
            validate_output(image, "trmnl_og")
            image.load()
        if hashlib.sha256(data).hexdigest() != status["images"][screen]:
            raise ValueError("Image does not match the completed sync manifest")
        result[screen] = data
    return result


def _write(path: Path, value: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _retry_at(header: str, now: datetime) -> datetime:
    try:
        value = (now + timedelta(seconds=int(header)) if header.isdecimal()
                 else parsedate_to_datetime(header))
        if value.tzinfo is None:
            raise ValueError("Retry date must include a timezone")
        return max(now + timedelta(minutes=5), value)
    except (ValueError, TypeError, OverflowError):
        return now + timedelta(minutes=5)


@contextmanager
def _lock(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "publish.lock"
    with path.open("x", encoding="utf-8") as stream:
        stream.write("One-shot delivery in progress; remove only after verifying it has stopped.\n")
    try:
        yield
    finally:
        path.unlink()


def publish(config: dict, directory: Path, state_dir: Path, *, execute: bool = False,
            now: datetime | None = None, client: httpx.Client | None = None) -> dict:
    """Reserve attempts before POST, preserving cooldown even after ambiguous failures."""
    now = now or datetime.now(UTC)
    if not config["enabled"]:
        return {"state": "disabled", "screens": {}}
    hooks = config["webhooks"]
    payloads = prepare(directory, tuple(hooks), now)
    if not execute:
        return {"state": "dry_run", "screens": dict.fromkeys(hooks, "validated")}
    if client is None:
        with httpx.Client(timeout=15, follow_redirects=False) as owned:
            return publish(config, directory, state_dir, execute=True, now=now, client=owned)
    results = {}
    with _lock(state_dir):
        for screen, data in payloads.items():
            # The endpoint itself is secret and must never be persisted in reports/state.
            key = hashlib.sha256(hooks[screen].encode()).hexdigest()
            state_file = state_dir / f"{key}.json"
            state = json.loads(state_file.read_text("utf-8")) if state_file.exists() else {}
            digest = hashlib.sha256(data).hexdigest()
            if state.get("result") == "uploaded" and state.get("sha256") == digest:
                results[screen] = "unchanged"
                continue
            if state.get("attempted_at") and now - utc_instant(state["attempted_at"]) < timedelta(
                    minutes=5):
                results[screen] = "cooldown"
                continue
            if state.get("retry_at") and now < utc_instant(state["retry_at"]):
                results[screen] = "cooldown"
                continue
            state.update(attempted_at=now.isoformat(), result="attempt_reserved")
            _write(state_file, state)
            try:
                response = client.post(hooks[screen], content=data,
                                       headers={"Content-Type": "image/png"},
                                       follow_redirects=False, timeout=15)
                outcome = "uploaded" if response.status_code == 200 else (
                    f"http_{response.status_code}")
                if response.status_code in {429, 503}:
                    state["retry_at"] = _retry_at(response.headers.get("Retry-After", ""),
                                                   now).isoformat()
            except httpx.HTTPError:
                outcome = "network_error"
            if outcome == "uploaded":
                # Success is cloud acceptance, not proof of a physical refresh.
                master = state_dir / f"{key}.png"
                temporary = master.with_suffix(".tmp")
                temporary.write_bytes(data)
                temporary.replace(master)
                state.update(sha256=digest, uploaded_at=now.isoformat())
                state.pop("retry_at", None)
            state["result"] = outcome
            _write(state_file, state)
            results[screen] = outcome
    failures = any(v not in {"uploaded", "unchanged", "cooldown"} for v in results.values())
    state = "failed" if failures else "deferred" if "cooldown" in results.values() else "complete"
    return {"state": state, "screens": results}
