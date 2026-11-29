"""Local OG administration and Docker entry point."""

import argparse
import base64
import binascii
import hmac
import json
import os
import re
import secrets
import signal
import threading
import time
from datetime import UTC, datetime, timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from backyard_birds.birdnet import utc_instant
from backyard_birds.illustrations import digest, write_json
from backyard_birds.terminus import TerminusAuthError, TerminusError, pixel_digest
from backyard_birds.terminus_service import INTERVALS, load_config, load_state, run

SCREEN = re.compile(r"backyard|field_guide|activity(?:_[2-9]|_[1-9][0-9]{1,4})?")
EDITABLE = ("poll_seconds", "rotation_seconds", "latest_hold_seconds", "min_publish_seconds")


def read_object(path: Path) -> dict:
    value = json.loads(path.read_text("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def validate_controls(value: dict) -> dict:
    if set(value) - {"paused", *EDITABLE} or type(value.get("paused", False)) is not bool:
        raise ValueError("Invalid OG settings")
    for key in EDITABLE:
        if key in value:
            low, high, _ = INTERVALS[key]
            if type(value[key]) is not int or not low <= value[key] <= high:
                raise ValueError(f"Invalid {key}")
    return value


def preview(root: Path, screen: str) -> bytes:
    if SCREEN.fullmatch(screen) is None:
        raise ValueError("Unknown view")
    status = read_object(root / "status.json")
    if screen not in status["playlist"]:
        raise ValueError("View is outside the current playlist")
    path = root / f"{screen}.png"
    if path.is_symlink() or path.stat().st_size > 1_000_000:
        raise ValueError("Invalid image file")
    data = path.read_bytes()
    if digest(data) != status["images"][screen] or read_object(root / "status.json") != status:
        raise ValueError("Preview changed during read")
    pixel_digest(data)
    return data


class Admin:
    def __init__(self, config: dict, render_dir: Path, state_dir: Path, password: str):
        if len(password) < 16:
            raise ValueError("Admin password must have at least 16 characters")
        self.config = config
        self.renders = render_dir
        self.state = state_dir
        self.password = f"admin:{password}".encode()
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()

    def controls(self) -> dict:
        try:
            return validate_controls(read_object(self.state / "admin-settings.json"))
        except FileNotFoundError:
            return {}

    def save(self, form: dict) -> None:
        if set(form) - {"csrf", "paused", *EDITABLE} or any(len(v) != 1 for v in form.values()):
            raise ValueError("Invalid settings form")
        if not hmac.compare_digest(form.get("csrf", [""])[0].encode(), self.token.encode()):
            raise PermissionError("Invalid form token")
        values = {key: int(form[key][0]) for key in EDITABLE}
        with self.lock:
            write_json(self.state / "admin-settings.json",
                       validate_controls(values | {"paused": form.get("paused") == ["1"]}))

    def page(self) -> str:
        def safe_read(path):
            try:
                return read_object(path)
            except (OSError, ValueError):
                return {}

        health = safe_read(self.state / "health.json")
        wake = health.get("device_refresh", {})
        wake_label = (f"{str(wake.get('phase', wake.get('state', ''))).replace('_', ' ').title()}"
                      f" · {wake.get('seconds', '?')} seconds between device checks" if wake
                      else "Fixed interval in Terminus")
        status = safe_read(self.renders / "status.json")
        schedule = load_state(self.state).get("schedule", {})
        controls = self.controls()
        now = datetime.now(UTC)
        label = health.get("state", "starting") if self.config["enabled"] else "disabled"
        checked = health.get("checked_at")
        poll = controls.get("poll_seconds", self.config["poll_seconds"])
        if self.config["enabled"] and checked and (
                now - utc_instant(checked) > timedelta(seconds=poll + 180)):
            label = "worker check overdue"
        source = status.get("state", "Awaiting first capture")
        if status.get("as_of") and (
                now - utc_instant(status["as_of"]) >
                timedelta(seconds=self.config["max_source_age_seconds"])):
            source = "Stale"
        cards = "".join(
            f'<article><h3>{escape(title)}</h3><p>Deferred</p><p>{escape(description)}</p></article>'
            for title, description in (
                ("E1003", "Native grayscale dashboards"),
                ("E1004", "Portrait color art rotation"),
                ("Portal", "1280 × 800 full-color dashboards"),
            )
        )
        fields = "".join(
            f'<label>{key.replace("_", " ").capitalize()}'
            f'<input required type="number" name="{key}" min="{INTERVALS[key][0]}" '
            f'max="{INTERVALS[key][1]}" value="{controls.get(key, self.config[key])}"></label>'
            for key in EDITABLE
        )
        views = []
        for name in status.get("playlist", []):
            if isinstance(name, str) and SCREEN.fullmatch(name):
                title = {"backyard": "Latest Bird Heard", "field_guide": "Field Guide",
                         "activity": "Bird Activity"}.get(name, name.replace("_", " ").title())
                views.append(f'<figure><figcaption>{title}</figcaption>'
                             f'<a href="/preview/{name}.png"><img loading="lazy" '
                             f'width="800" height="480" src="/preview/{name}.png" '
                             f'alt="{title}"></a></figure>')
        pause = "checked" if controls.get("paused") else ""
        return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Our Backyard Birds · Admin</title>
<style>
body{{background:#f7f5ed;color:#222d23;font:16px system-ui;margin:0}}
main{{max-width:1120px;margin:auto;padding:24px}}
h1,h2,h3{{font-family:Georgia,serif}} h1{{font-size:clamp(2rem,5vw,3.6rem)}}
section,article,figure{{background:#fff;border:1px solid #ccd2c5;padding:16px;margin:0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}}
form,label{{display:grid;gap:6px}} form{{max-width:600px}} input,button{{font:inherit}}
button{{padding:8px;color:white;background:#294b35;border:0}}
img{{max-width:100%;height:auto}} a{{color:#294b35}} dd{{margin:0 0 8px}}
</style><main><h1>Our Backyard Birds</h1><h2>Displays</h2>
<div class="grid"><article><h3>TRMNL OG</h3><p>{escape(str(label))}</p>
<p>800 × 480 monochrome · Terminus</p></article>{cards}</div>
<h2>OG delivery</h2><section><dl>
<dt>Worker checked at</dt><dd>{escape(str(checked or "Awaiting first poll"))}</dd>
<dt>Worker detail</dt><dd>{escape(str(health.get("detail", "—")))}</dd>
<dt>Companion wake schedule</dt><dd>{escape(wake_label)}</dd>
<dt>BirdNET source</dt><dd>{escape(str(source))}</dd>
<dt>Source captured at</dt><dd>{escape(str(status.get("as_of", "Unavailable")))}</dd>
<dt>Last Terminus handoff</dt><dd>{escape(str(schedule.get("sent_at", "Unavailable")))}</dd>
<dt>Last selected view</dt><dd>{escape(str(schedule.get("screen", "Unavailable")))}</dd></dl>
<form method="post" action="/settings">
<input type="hidden" name="csrf" value="{self.token}">{fields}
<label><span><input type="checkbox" name="paused" value="1" {pause}> Pause delivery</span></label>
<button>Save OG settings</button></form></section>
<h2>OG previews</h2><div class="grid">{"".join(views) or "<p>Awaiting a render.</p>"}</div>
</main></html>"""

    def server(self, host: str, port: int) -> ThreadingHTTPServer:
        admin = self

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(5)

            def authorized(self):
                header = self.headers.get("Authorization", "")
                try:
                    user = base64.b64decode(header[6:], validate=True) if (
                        header.startswith("Basic ") and len(header) < 4096) else b""
                except (ValueError, binascii.Error):
                    user = b""
                if hmac.compare_digest(user, admin.password):
                    return True
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="Backyard Birds"')
                self.end_headers()
                return False

            def respond(self, data, media):
                self.send_response(200)
                self.send_header("Content-Type", media)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy",
                                 "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; "
                                 "form-action 'self'; frame-ancestors 'none'")
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if not self.authorized():
                    return
                if self.path == "/":
                    try:
                        content = admin.page().encode()
                    except (OSError, ValueError, KeyError, TypeError):
                        self.send_error(503, "Local admin state unavailable")
                        return
                    self.respond(content, "text/html; charset=utf-8")
                    return
                if self.path.startswith("/preview/") and self.path.endswith(".png"):
                    try:
                        data = preview(admin.renders, self.path[9:-4])
                    except (OSError, ValueError, KeyError, TypeError):
                        self.send_error(404, "Preview unavailable")
                        return
                    self.respond(data, "image/png")
                    return
                self.send_error(404)

            def do_POST(self):
                if not self.authorized():
                    return
                if self.path != "/settings":
                    self.send_error(404)
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    if not 0 < length <= 4096 or self.headers.get_content_type() != (
                            "application/x-www-form-urlencoded"):
                        raise ValueError("Invalid settings request")
                    form = parse_qs(self.rfile.read(length).decode(), max_num_fields=8)
                    admin.save(form)
                except PermissionError:
                    self.send_error(403)
                    return
                except (ValueError, KeyError):
                    self.send_error(400, "Invalid OG settings")
                    return
                except OSError:
                    self.send_error(503, "Settings could not be saved")
                    return
                self.send_response(303)
                self.send_header("Location", "/")
                self.end_headers()

            def log_message(self, *args):
                pass

        return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("/config/terminus.json"))
    parser.add_argument("--data-dir", type=Path, default=Path("/data"))
    parser.add_argument("--admin-password-file", type=Path, default=Path("/secrets/admin-password"))
    args = parser.parse_args()
    config = load_config(args.config)
    state = args.data_dir / "state"
    renders = args.data_dir / "renders"
    admin = Admin(config, renders, state, args.admin_password_file.read_text("utf-8").strip())

    def stop(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    with admin.server(os.environ.get("BACKYARD_ADMIN_HOST", "127.0.0.1"), 8080) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            while True:
                if config["enabled"]:
                    try:
                        run(config, args.data_dir, renders, state, execute=True,
                            controls=admin.controls)
                    except FileExistsError:
                        raise SystemExit("Another worker owns the data directory") from None
                    except (OSError, ValueError, KeyError, TypeError) as exc:
                        write_json(state / "health.json", {
                            "state": ("Terminus authentication required"
                                      if isinstance(exc, TerminusAuthError) else
                                      "Worker unavailable"),
                            "detail": str(exc) if isinstance(exc, TerminusError) else
                            "Check configuration, file permissions and delivery ownership",
                            "checked_at": datetime.now(UTC).isoformat(),
                        })
                time.sleep(60)
        finally:
            server.shutdown()
            thread.join(timeout=5)


if __name__ == "__main__":
    main()
