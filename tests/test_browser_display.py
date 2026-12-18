"""Browser profile isolation, truthful fallback and route boundaries."""

import threading
from datetime import datetime
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.browser_display import (
    SIZES,
    Observation,
    export_preview,
    preview_server,
    render_observation,
)


def observation(**changes):
    value = {"id": 123, "commonName": "Carolina Wren",
             "scientificName": "Thryothorus ludovicianus",
             "timestamp": "2026-12-18T10:28:40-05:00", "confidence": .99}
    return Observation.parse(value | changes)


@pytest.mark.parametrize("orientation", SIZES)
def test_profiles_deterministic_without_mutating_master(orientation):
    art = Image.new("RGB", (512, 768), "white")
    art.putpixel((256, 384), (80, 50, 10))
    before = art.tobytes()
    first, button = render_observation(observation(), art, orientation)
    second, _ = render_observation(observation(), art, orientation)
    assert first.size == SIZES[orientation]
    assert first.tobytes() == second.tobytes()
    assert art.tobytes() == before
    if orientation == 'landscape':
        assert 0 <= button[0] < button[2] < first.width
        assert 0 <= button[1] < button[3] < first.height
    else:
        assert button is None
        codes = zxingcpp.read_barcodes(first)
        assert [code.text for code in codes] == ['http://birdnet.local/ui/detections/123']


def test_missing_art_and_notes_remain_readable():
    event = observation(commonName="Unknown record", scientificName="Example species")
    image, _ = render_observation(event, None, "landscape")
    assert image.size == (1280, 800)
    with pytest.raises(ValueError, match="orientation"):
        render_observation(event, None, "square")


@pytest.mark.parametrize("changes", [
    {"id": 0}, {"commonName": ""}, {"confidence": float("nan")},
    {"timestamp": "2026-12-18T10:00:00"}, {"verified": "false_positive"},
])
def test_bad_observation_is_rejected(changes):
    with pytest.raises(ValueError):
        observation(**changes)


def test_dst_aware_time_and_long_name_fit():
    event = observation(commonName="Black-crowned Night Heron",
                        scientificName="Nycticorax nycticorax",
                        timestamp="2026-11-01T01:30:00-05:00")
    assert isinstance(event.timestamp, datetime)
    render_observation(event, None, "portrait")


def test_prepared_route_does_not_expose_source_files(tmp_path):
    export_preview(observation(), None, tmp_path)
    (tmp_path / "secret.json").write_text('{"key":"not public"}')
    server = preview_server(tmp_path, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with urlopen(base + "/display/observation/123?orientation=portrait") as response:
            html = response.read().decode()
            assert "orientation=portrait" in response.url
            assert 'preload="none"' in html
            assert "autoplay" not in html
        for path in ("/secret.json", "/display/observation/123?orientation=square",
                     "/display/observation/999?orientation=landscape", "/../secret.json"):
            with pytest.raises(HTTPError) as error:
                urlopen(base + path)
            assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
