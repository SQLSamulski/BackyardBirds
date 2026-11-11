"""Rarity shape and final-line alignment measured from rendered pixels."""

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageFont

from backyard_birds.markers import draw_rarity_star
from backyard_birds.native_dashboard import NativePage
from backyard_birds.typography import FONTS, font, text_box


@pytest.mark.parametrize("status", ["rare", "very_rare"])
@pytest.mark.parametrize("name", ["Fish Crow", "Red-shouldered Hawk", "Very long bird name"])
@pytest.mark.parametrize("native", [False, True])
def test_star_bottom_matches_final_text_ink_and_has_fixed_gap(status, name, native):
    size = (500, 300) if native else (240, 100)
    box = (10, 30, 260, 240) if native else (10, 20, 150, 90)
    reserve, gap = (36, 12) if native else (18, 6)
    narrow = (box[0], box[1], box[2]-reserve, box[3])
    if native:
        marked, plain = NativePage(size), NativePage(size)
        marked.text(name, box, 30, minimum=30, rarity=status)
        last = plain.text(name, narrow, 30, minimum=30)
        last_image = NativePage(size)
        last_image.text(last[-1], (10, 30, 400, 240), 30, minimum=30)
        last_line = ImageChops.invert(last_image.image.convert('L')).getbbox()
        result, reference = marked.image.convert('L'), plain.image.convert('L')
        face = ImageFont.truetype(str(FONTS/'LiberationSans-Regular.ttf'), 30,
                                 layout_engine=ImageFont.Layout.BASIC)
    else:
        result, reference = Image.new('L', size, 255), Image.new('L', size, 255)
        text_box(ImageDraw.Draw(result), name, box, 12, rarity=status)
        last = text_box(ImageDraw.Draw(reference), name, narrow, 12)
        last_image = Image.new('L', size, 255)
        text_box(ImageDraw.Draw(last_image), last[-1], (10, 20, 230, 90), 12)
        last_line = ImageChops.invert(last_image).getbbox()
        face = font(12)
    if len(last) == 1:
        bounds = face.getbbox(last[0], anchor='lt')
        padding = max(0, (25 if native else 13)-(bounds[3]-bounds[1]))
        reference = ImageChops.offset(reference, 0, padding)
    symbol = ImageChops.difference(result, reference).getbbox()
    text = ImageChops.invert(reference).getbbox()
    assert symbol and text
    assert symbol[3] == text[3]  # Exclusive lower bounds of actual text and symbol ink.
    assert symbol[0]-last_line[2] == gap
    assert symbol[2] <= box[2]+1


def test_outline_has_white_center_and_same_bounds_as_filled_star():
    outline, solid = Image.new('L', (32, 32), 255), Image.new('L', (32, 32), 255)
    draw_rarity_star(ImageDraw.Draw(outline), 8, 24, filled=False)
    draw_rarity_star(ImageDraw.Draw(solid), 8, 24)
    assert outline.getpixel((14, 18)) == 255
    assert solid.getpixel((14, 18)) == 0
    assert ImageChops.invert(outline).getbbox() == ImageChops.invert(solid).getbbox()
