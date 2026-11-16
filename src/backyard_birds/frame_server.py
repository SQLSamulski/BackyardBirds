"""A read-only LAN frame handoff, not a BYOS server or an administration interface."""

import hmac
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backyard_birds.illustrations import digest


class FrameServer:
    def __init__(self, root: Path, host: str, port: int, *,
                 ha_json: Path | None = None, ha_token: str | None = None):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ha/summary.json":
                    self.ha_summary(False)
                else:
                    self.frame(False)

            def do_HEAD(self):
                if self.path == "/ha/summary.json":
                    self.ha_summary(True)
                else:
                    self.frame(True)

            def ha_summary(self, head: bool):
                if ha_json is None or ha_token is None:
                    self.send_error(404)
                    return
                supplied = self.headers.get("X-Backyard-Token", "")
                if not hmac.compare_digest(supplied, ha_token):
                    self.send_error(403)
                    return
                try:
                    if ha_json.is_symlink() or not ha_json.is_file():
                        raise OSError
                    size = ha_json.stat().st_size
                    if not 0 < size <= 65_536:
                        raise OSError
                    data = ha_json.read_bytes()
                except OSError:
                    self.send_error(503, "Summary not ready")
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                if not head:
                    self.wfile.write(data)

            def frame(self, head: bool):
                matched = re.fullmatch(r"/frames/([a-f0-9]{64})\.png", self.path)
                if matched is None:
                    self.send_error(404)
                    return
                path = root / (matched[1]+".png")
                try:
                    if path.is_symlink() or path.stat().st_size > 1_000_000:
                        raise OSError
                    data = path.read_bytes()
                    if digest(data) != matched[1]:
                        raise OSError
                except OSError:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "private, max-age=3600, immutable")
                self.end_headers()
                if not head:
                    self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer((host, port), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
