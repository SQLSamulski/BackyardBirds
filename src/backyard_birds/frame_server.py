"""A read-only LAN frame handoff, not a BYOS server or an administration interface."""

import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backyard_birds.illustrations import digest


class FrameServer:
    def __init__(self, root: Path, host: str, port: int):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.frame(False)

            def do_HEAD(self):
                self.frame(True)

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
