"""Owner-requested QR labels, unified study panel and readable row separation."""

from pathlib import Path

import pytest
import zxingcpp
from PIL import Image, ImageDraw

from backyard_birds.components import draw_know_more, draw_recent_birds
from backyard_birds.field_guide import register_entries, render_field_guide
from backyard_birds.fixture import Bird, load_fixture


@pytest.mark.parametrize("title", ["Go to Dashboard", "Learn More"])
def test_contextual_qr_labels_preserve_scan_and_quiet_zone(title):
    image = Image.new("1", (800, 480), 1)
    target = "https://example.invalid/ui/dashboard"
    draw_know_more(image, target, title=title)
    assert zxingcpp.read_barcode(image.convert("L")).text == target
    assert image.convert("L").crop((638, 347, 778, 354)).getextrema() == (255, 255)


def test_recent_separator_is_sparse_ink_between_complete_groups():
    image = Image.new("1", (800, 480), 1)
    draw_recent_birds(image, (Bird("American Crow", "Corvus brachyrhynchos", "5:22 PM"),
                              Bird("Fish Crow", "Corvus ossifragus", "5:20 PM")))
    pixels = [image.getpixel((x, 178)) for x in range(644, 775)]
    assert 0 < pixels.count(0) < len(pixels) / 2


def test_species_study_has_one_full_height_frame_and_spaced_register(monkeypatch):
    import backyard_birds.field_guide as guide

    original = guide.text_box
    ink = {}

    def capture(draw, value, box, size=18, style="sans", **kwargs):
        mask = Image.new("L", (800, 480), 255)
        original(ImageDraw.Draw(mask), value, box, size, style, **kwargs)
        ink[value] = mask.point(lambda p: 255 - p).getbbox()
        return original(draw, value, box, size, style, **kwargs)

    monkeypatch.setattr(guide, "text_box", capture)
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_collection.json")
    image = render_field_guide(day)
    assert all(image.getpixel((632, y)) == 0 for y in range(120, 473))
    entries = register_entries(day)
    for previous, following in zip(entries, entries[1:], strict=False):
        assert ink[following.bird.common_name][1] - ink[previous.bird.scientific_name][3] >= 8
    assert ink[entries[-1].bird.scientific_name][3] < 432
    assert zxingcpp.read_barcode(image.convert("L"))
