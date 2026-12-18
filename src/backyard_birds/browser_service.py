"""Independent LAN observation renderer. No MQTT, generation, HA credentials or Terminus."""

import hashlib
import json
import os
import re
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from backyard_birds.art_plate import PlateCatalog
from backyard_birds.browser_display import Observation, render_observation, wrapper

VERSION = hashlib.sha256(b''.join(Path(__file__).with_name(name).read_bytes() for name in
                                 ('browser_display.py', 'browser_service.py', 'accounts.py',
                                  'typography.py'))).hexdigest()[:16]
EVENT = re.compile(r'[1-9][0-9]{0,9}')


def origin(value: str) -> str:
    parts = urlsplit(value)
    if (parts.scheme not in {'http', 'https'} or not parts.hostname or parts.username
            or parts.password or parts.query or parts.fragment or parts.path not in {'', '/'}):
        raise ValueError('Configure an HTTP(S) origin without credentials or a path')
    return value.rstrip('/')


def atomic(path: Path, data: bytes):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_bytes(data)
    temporary.replace(path)


class ObservationService:
    def __init__(self, source: str, catalog: Path, root: Path, *,
                 client: httpx.Client | None = None, max_events: int = 100,
                 audio_webhook: str | None = None):
        self.source = origin(source)
        self.catalog, self.root = catalog.resolve(), root
        self.max_events = max_events
        self.audio_webhook = audio_webhook
        if audio_webhook:
            parts = urlsplit(audio_webhook)
            origin(f'{parts.scheme}://{parts.netloc}')
            if (not re.fullmatch(r'/api/webhook/[A-Za-z0-9_-]{20,128}', parts.path)
                    or parts.query or parts.fragment):
                raise ValueError('Use a scoped HA audio webhook URL')
        if not 1 <= max_events <= 1000 or not catalog.is_dir():
            raise ValueError('Configure a readable artwork catalog and bounded cache')
        self.root.mkdir(parents=True, exist_ok=True)
        self.client = client or httpx.Client(timeout=httpx.Timeout(8, connect=3),
                                            trust_env=False, follow_redirects=False)
        self.lock = threading.RLock()
        self.slots = threading.BoundedSemaphore(4)
        self.last_error = ''
        self.last_render = None
        self.started = time.monotonic()
        atomic(root / 'index.html', wrapper(preview=False).encode())

    def fetch(self, path: str, limit: int, media: str) -> bytes:
        with self.client.stream('GET', self.source + path) as response:
            response.raise_for_status()
            if media not in response.headers.get('content-type', '').lower():
                raise ValueError('Unexpected BirdNET response type')
            chunks, size = [], 0
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > limit:
                    raise ValueError('BirdNET response exceeded size bound')
                chunks.append(chunk)
        return b''.join(chunks)

    def artwork(self, name: str):
        approved = PlateCatalog(self.catalog).resolve(name)
        if approved is not None:
            return approved.image, 'approved'
        # Owners explicitly select cached studies; never promote or generate one here.
        try:
            selections = json.loads((self.catalog / 'browser-selections.json').read_text('utf-8'))
            relative = selections.get(name)
            if relative:
                path = (self.catalog / relative).resolve()
                if self.catalog not in path.parents or path.is_symlink():
                    raise ValueError('Artwork selection escapes catalog')
                study = PlateCatalog.preview(name, path)
                if study is not None:
                    return study.image, 'generated-unreviewed'
        except (OSError, json.JSONDecodeError):
            pass
        return None, 'text-only'

    def prepare(self, identifier: str) -> dict:
        if EVENT.fullmatch(identifier) is None:
            raise ValueError('Invalid observation ID')
        with self.lock:
            marker = self.root / f'{identifier}.json'
            if marker.is_file() and not marker.is_symlink():
                try:
                    saved = json.loads(marker.read_text('utf-8'))
                except (OSError, ValueError):
                    saved = {}
                if (saved.get('version') == VERSION and saved.get('source') == self.source
                        and all((self.root / f'{identifier}-{o}.jpg').is_file()
                                for o in ('landscape', 'portrait'))):
                    return saved
            try:
                value = json.loads(self.fetch(f'/api/v2/detections/{identifier}',
                                             65_536, 'application/json'))
                event = Observation.parse(value)
                if str(event.id) != identifier:
                    raise ValueError('BirdNET returned a different observation')
                art, status = self.artwork(event.scientific_name)
                for orientation in ('landscape', 'portrait'):
                    image, _ = render_observation(event, art, orientation,
                                                   birdnet_origin=self.source)
                    target = self.root / f'{identifier}-{orientation}.jpg'
                    temporary = target.with_suffix('.jpg.tmp')
                    image.save(temporary, format='JPEG', quality=90, optimize=True)
                    temporary.replace(target)
                saved = {'version': VERSION, 'observation_id': event.id,
                         'source': self.source, 'artwork_status': status,
                         'has_clip': bool(value.get('clipName')),
                         'rendered_at': datetime.now(UTC).isoformat()}
                atomic(marker, json.dumps(saved).encode())
                self.last_render, self.last_error = saved['rendered_at'], ''
                self.trim(identifier)
                return saved
            except (OSError, ValueError, KeyError, TypeError, httpx.HTTPError) as exc:
                self.last_error = type(exc).__name__
                raise

    def trim(self, current: str):
        markers = sorted(self.root.glob('[0-9]*.json'), key=lambda p: p.stat().st_mtime,
                         reverse=True)
        for marker in markers[self.max_events:]:
            if marker.stem == current or EVENT.fullmatch(marker.stem) is None:
                continue
            for suffix in ('.json', '.wav', '-landscape.jpg', '-portrait.jpg'):
                (self.root / (marker.stem + suffix)).unlink(missing_ok=True)

    def audio(self, identifier: str) -> Path:
        with self.lock:
            saved = self.prepare(identifier)
            if not saved['has_clip']:
                raise FileNotFoundError('No recording for this observation')
            target = self.root / f'{identifier}.wav'
            if not target.is_file():
                data = self.fetch(f'/api/v2/audio/{identifier}', 8_000_000, 'audio/')
                if not data.startswith(b'RIFF'):
                    raise ValueError('Expected the observation WAV recording')
                atomic(target, data)
            return target

    def server(self, host: str, port: int):
        service = self

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(15)

            def respond(self, data: bytes, media: str, *, head: bool = False):
                self.send_response(200)
                self.send_header('Content-Type', media)
                self.send_header('Content-Length', str(len(data)))
                self.send_header('Cache-Control', 'no-cache')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Referrer-Policy', 'no-referrer')
                self.send_header('Content-Security-Policy', "default-src 'none'; "
                                 "img-src 'self'; media-src 'self'; connect-src 'self'; "
                                 "script-src 'unsafe-inline'; "
                                 "style-src 'unsafe-inline'; frame-ancestors 'none'")
                self.end_headers()
                if not head:
                    self.wfile.write(data)

            def do_HEAD(self):
                self.dispatch(True)

            def do_GET(self):
                self.dispatch(False)

            def do_POST(self):
                match = re.fullmatch(r'/api/observations/([1-9][0-9]{0,9})/listen', self.path)
                if match is None:
                    self.send_error(404)
                    return
                if (service.audio_webhook is None
                        or not (service.root / f'{match[1]}.json').is_file()):
                    self.send_error(503, 'Prepared recording playback is unavailable')
                    return
                try:
                    response = service.client.post(service.audio_webhook,
                                                   json={'detection_id': int(match[1])})
                    response.raise_for_status()
                except httpx.HTTPError:
                    self.send_error(503, 'Speaker temporarily unavailable')
                    return
                self.respond(b'{"accepted":true}', 'application/json')

            def dispatch(self, head):
                if not service.slots.acquire(blocking=False):
                    self.send_error(503, 'Renderer busy; retry later')
                    return
                try:
                    self.handle_read(head)
                finally:
                    service.slots.release()

            def handle_read(self, head: bool):
                parsed = urlsplit(self.path)
                try:
                    if parsed.path == '/healthz':
                        data = {'ready': True, 'version': VERSION,
                                'uptime_seconds': int(time.monotonic() - service.started),
                                'last_render': service.last_render,
                                'last_error': service.last_error}
                        self.respond(json.dumps(data).encode(), 'application/json', head=head)
                        return
                    route = re.fullmatch(r'/(display/observation|api/observations)/'
                                         r'([1-9][0-9]{0,9})(/prepare)?', parsed.path)
                    if route:
                        query = parse_qs(parsed.query)
                        choices = query.get('orientation', ['landscape'])
                        if len(choices) != 1 or choices[0] not in {'landscape', 'portrait'}:
                            self.send_error(400, 'Choose landscape or portrait')
                            return
                        saved = service.prepare(route[2])
                        path = '/index.html?' + urlencode({'observation': route[2],
                                                          'orientation': choices[0],
                                                          'v': VERSION})
                        if route[1] == 'api/observations' and route[3] == '/prepare':
                            data = {'ready': True, 'path': path,
                                    'artwork_status': saved['artwork_status']}
                            self.respond(json.dumps(data).encode(), 'application/json', head=head)
                        elif route[1] == 'display/observation' and route[3] is None:
                            self.send_response(302)
                            self.send_header('Location', path)
                            self.end_headers()
                        else:
                            self.send_error(404)
                        return
                    allowed = re.fullmatch(r'/(index\.html|[1-9][0-9]{0,9}-'
                                           r'(?:landscape|portrait)\.jpg|'
                                           r'[1-9][0-9]{0,9}\.wav)', parsed.path)
                    if allowed is None:
                        self.send_error(404)
                        return
                    target = service.root / allowed[1]
                    if target.suffix == '.wav':
                        target = service.audio(target.stem)
                    if (target.is_symlink() or not target.is_file()
                            or target.stat().st_size > 8_000_000):
                        raise FileNotFoundError
                    self.respond(target.read_bytes(), {'.html': 'text/html; charset=utf-8',
                                 '.jpg': 'image/jpeg', '.wav': 'audio/wav'}[target.suffix],
                                 head=head)
                except FileNotFoundError:
                    self.send_error(404, 'Prepared observation unavailable')
                except httpx.HTTPStatusError as exc:
                    self.send_error(404 if exc.response.status_code == 404 else 503,
                                    'BirdNET observation unavailable')
                except (OSError, ValueError, KeyError, TypeError, httpx.HTTPError):
                    self.send_error(503, 'Observation temporarily unavailable')

            def log_message(self, *_args):
                pass  # Do not emit private observation IDs or recordings to access logs.

        return ThreadingHTTPServer((host, port), Handler)


def main():
    audio_file = os.environ.get('HA_BIRD_AUDIO_WEBHOOK_FILE')
    service = ObservationService(os.environ['BIRDNET_ORIGIN'],
                                 Path(os.environ.get('BIRD_ART_CATALOG', '/catalog')),
                                 Path(os.environ.get('BIRD_DISPLAY_STATE', '/state')),
                                 audio_webhook=Path(audio_file).read_text().strip()
                                 if audio_file else None)
    with service.server(os.environ.get('BIRD_DISPLAY_HOST', '0.0.0.0'),
                        int(os.environ.get('BIRD_DISPLAY_PORT', '8097'))) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
