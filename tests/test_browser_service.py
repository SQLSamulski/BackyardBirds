"""Isolated read-only service: exact events, cache limits, lazy audio and errors."""

import json
import threading
from pathlib import Path

import httpx
import pytest
import zxingcpp
from PIL import Image

from backyard_birds.browser_service import ObservationService, origin


def event(identifier=123):
    return {'id': identifier, 'commonName': 'Carolina Wren',
            'scientificName': 'Thryothorus ludovicianus', 'confidence': .99,
            'timestamp': '2026-12-18T10:00:00-05:00', 'clipName': 'example.wav'}


def service(tmp_path, callback, **kwargs):
    catalog = tmp_path / 'catalog'
    catalog.mkdir(exist_ok=True)
    return ObservationService(
        'http://birdnet.example', catalog, tmp_path / 'state',
        client=httpx.Client(transport=httpx.MockTransport(callback)), **kwargs)


def test_exact_event_cache_and_lazy_audio(tmp_path):
    requests = []

    def upstream(request):
        requests.append(request.url.path)
        if '/audio/' in request.url.path:
            return httpx.Response(200, content=b'RIFFexample WAV',
                                  headers={'content-type': 'audio/wav'})
        return httpx.Response(200, json=event())

    app = service(tmp_path, upstream)
    result = app.prepare('123')
    assert result['artwork_status'] == 'text-only'
    app.prepare('123')
    assert requests == ['/api/v2/detections/123']
    with Image.open(app.root / '123-portrait.jpg') as plate:
        assert zxingcpp.read_barcodes(plate)[0].text == (
            'http://birdnet.example/ui/detections/123')
    assert app.audio('123').read_bytes().startswith(b'RIFF')
    app.audio('123')
    assert requests == ['/api/v2/detections/123', '/api/v2/audio/123']
    (app.root / '123.json').write_text('{invalid')
    app.prepare('123')
    assert len(requests) == 3


def test_wrong_identity_and_false_positive_never_publish(tmp_path):
    for value in (event(999), event() | {'verified': 'false_positive'}):
        app = service(tmp_path, lambda _, value=value: httpx.Response(200, json=value))
        with pytest.raises(ValueError):
            app.prepare('123')
        assert not (app.root / '123-landscape.jpg').exists()


def test_cache_retention_does_not_touch_catalog(tmp_path):
    def upstream(request):
        return httpx.Response(200, json=event(int(request.url.path.split('/')[-1])))

    app = service(tmp_path, upstream, max_events=1)
    sentinel = app.catalog / 'do-not-change.txt'
    sentinel.write_text('catalog is read only')
    app.prepare('123')
    app.prepare('124')
    assert not (app.root / '123.json').exists()
    assert (app.root / '124.json').is_file()
    assert sentinel.read_text() == 'catalog is read only'


@pytest.mark.parametrize('url', ['file:///etc/passwd', 'http://u:p@server',
                                 'http://server/path', 'http://server?key=x'])
def test_origin_has_no_credentials_or_arbitrary_path(url):
    with pytest.raises(ValueError):
        origin(url)


def test_routes_health_prepare_and_source_failure(tmp_path):
    def upstream(request):
        if request.url.path.endswith('/404'):
            return httpx.Response(404)
        return httpx.Response(200, json=event())

    app = service(tmp_path, upstream)
    server = app.server('127.0.0.1', 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{server.server_port}',
                          trust_env=False) as client:
            assert client.get('/healthz').json()['ready']
            response = client.get('/api/observations/123/prepare?orientation=landscape')
            assert response.json()['ready']
            path = response.json()['path']
            assert 'observation=123' in path
            assert 'LAYOUT PREVIEW' not in client.get(path).text
            assert client.get('/display/observation/404').status_code == 404
            assert client.get('/display/observation/123?orientation=unknown').status_code == 400
            assert client.get('/123.json').status_code == 404
            assert client.get('/../catalog/do-not-change.txt').status_code == 404
            assert client.post('/settings', json={}).status_code == 404
            assert client.head('/healthz').content == b''
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_art_selection_cannot_escape_catalog(tmp_path):
    app = service(tmp_path, lambda _: httpx.Response(200, json=event()))
    (app.catalog / 'browser-selections.json').write_text(json.dumps({
        'Thryothorus ludovicianus': '../outside/candidate.json'}))
    with pytest.raises(ValueError, match='escapes catalog'):
        app.artwork('Thryothorus ludovicianus')
    assert not list(Path(app.root).glob('*.jpg'))


def test_speaker_requests_only_forward_prepared_identity(tmp_path):
    forwarded = []

    def upstream(request):
        if request.method == 'POST':
            forwarded.append(json.loads(request.content))
            return httpx.Response(200)
        return httpx.Response(200, json=event())

    app = service(tmp_path, upstream,
                  audio_webhook='http://ha.example/api/webhook/example_scoped_audio_hook_123')
    app.prepare('123')
    server = app.server('127.0.0.1', 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{server.server_port}',
                          trust_env=False) as client:
            assert client.post('/api/observations/999/listen').status_code == 503
            assert client.post('/api/observations/123/listen').json()['accepted']
            assert forwarded == [{'detection_id': 123}]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
