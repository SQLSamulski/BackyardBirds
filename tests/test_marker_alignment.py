"""Rarity symbols are ordinary inline glyphs in the selected text face."""
import pytest
from PIL import Image, ImageDraw

from backyard_birds.native_dashboard import NativePage
from backyard_birds.typography import font, lines, text_box


@pytest.mark.parametrize("status,glyph", [("rare", "☆"), ("very_rare", "★")])
@pytest.mark.parametrize("name", ["Fish Crow", "Red-shouldered Hawk", ""])
@pytest.mark.parametrize("native", [False, True])
def test_marker_is_identical_to_inline_text(status, glyph, name, native):
    if native:
        actual, expected = NativePage((400, 200)), NativePage((400, 200))
        a = actual.text(name, (10, 20, 240, 180), 30, rarity=status)
        b = expected.text(name + "\u00a0" + glyph, (10, 20, 240, 180), 30)
        assert actual.image.tobytes() == expected.image.tobytes()
    else:
        actual, expected = Image.new("L", (240, 100), 255), Image.new("L", (240, 100), 255)
        a = text_box(ImageDraw.Draw(actual), name, (10, 20, 150, 90), 12, rarity=status)
        b = text_box(ImageDraw.Draw(expected), name + "\u00a0" + glyph,
                     (10, 20, 150, 90), 12)
        assert actual.tobytes() == expected.tobytes()
    assert a == b
    if name:
        assert a[-1] not in {"☆", "★"}

@pytest.mark.parametrize("style", ["sans", "serif", "bold", "italic"])
def test_fonts_have_distinct_real_star_glyphs(style):
    face = font(16, style)
    assert bytes(face.getmask("☆")) != bytes(face.getmask("★"))
    assert bytes(face.getmask("☆")) != bytes(face.getmask("\uffff"))
    assert lines("Red-shouldered Hawk\u00a0☆", face, 120)[-1].endswith("Hawk ☆")

@pytest.mark.parametrize("size", [12, 16])
def test_existing_text_preserves_original_pixels_and_advances(size):
    from PIL import ImageFont

    from backyard_birds.typography import FONTS
    original = ImageFont.truetype(str(FONTS / f"TRMNL{size}-Regular.ttf"), size,
                                  layout_engine=ImageFont.Layout.BASIC)
    modified = font(size)
    for text in ["Red-shouldered Hawk", "Fish Crow", "Updated · 8:00 PM"]:
        assert modified.getlength(text) == original.getlength(text)
        assert bytes(modified.getmask(text)) == bytes(original.getmask(text))
