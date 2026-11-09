"""Latest-bird QR opens the latest backyard event, retaining its reader-facing label."""

from datetime import UTC, datetime, timedelta

import pytest
import zxingcpp
from PIL import Image, ImageDraw

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.live import to_day
from backyard_birds.renderer import save_png


@pytest.mark.parametrize("profile", ["trmnl_og", "seeed_e1003"])
@pytest.mark.parametrize("empty", [False, True])
def test_latest_event_qr_and_label_preserve_other_screen_destinations(
        tmp_path, monkeypatch, profile, empty):
    now = datetime(2026, 11, 9, 20, tzinfo=UTC)
    origin = "http://birdnet.example.invalid"
    rows = () if empty else (
        Detection(4, now-timedelta(minutes=3), "American Crow", "Corvus brachyrhynchos", .95),
        Detection(8, now-timedelta(minutes=2), "White-throated Sparrow",
                  "Zonotrichia albicollis", .95),
        Detection(9, now-timedelta(minutes=1), "White-throated Sparrow",
                  "Zonotrichia albicollis", .95))
    day = to_day(Snapshot(origin, origin, now, now, "test", rows))
    expected = origin + ("/ui/dashboard" if empty else "/ui/detections/9")
    assert day.qr_target == expected
    assert day.activity_qr == origin + "/ui/dashboard"
    if not empty:
        assert day.catalog[0].qr_target == expected
    labels = []
    original = ImageDraw.ImageDraw.text

    def capture(self, xy, text, *args, **kwargs):
        labels.append(text)
        return original(self, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    output = tmp_path / "backyard.png"
    save_png(day, output, "backyard", profile=profile)
    assert "Learn & Listen" in labels
    with Image.open(output) as image:
        assert zxingcpp.read_barcode(image).text == expected
