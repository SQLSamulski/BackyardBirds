"""Native strikes remain readable and bounded without scaled intermediate sizes."""

import pytest
from PIL import Image, ImageDraw

from backyard_birds.typography import font, text_box


@pytest.mark.parametrize(("requested", "native"), [(12, 12), (14, 12), (15, 12),
                                                  (16, 16), (18, 16), (22, 16)])
def test_sans_uses_only_native_strikes(requested, native):
    face = font(requested)
    assert face.size == native
    assert face.getname()[0] == f"Backyard TRMNL{native}-Regular"
    assert font(requested, "serif").size == requested


@pytest.mark.parametrize("value", ["", "Last heard · 5:22 PM", "UnbrokenName" * 60])
def test_pixel_text_empty_normal_and_overflow_are_bounded(value):
    image = Image.new("1", (180, 60), 1)
    displayed = text_box(ImageDraw.Draw(image), value, (8, 8, 172, 52), 16)
    ink = image.convert("L").point(lambda p: 255 - p).getbbox()
    if value:
        assert ink is not None
        assert 8 <= ink[0] < ink[2] <= 172
        assert 8 <= ink[1] < ink[3] <= 52
    else:
        assert displayed == () and ink is None


def test_pixel_text_rejects_box_too_short_for_a_strike():
    with pytest.raises(ValueError, match="no room"):
        text_box(ImageDraw.Draw(Image.new("1", (100, 10), 1)), "Bird", (0, 0, 100, 10))
