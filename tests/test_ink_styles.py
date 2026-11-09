"""Native conversion from grayscale originals, without dithering screen typography or QR."""

import io
from dataclasses import replace
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image, ImageChops, ImageDraw

from backyard_birds.fixture import load_fixture
from backyard_birds.illustrations import derivative
from backyard_birds.renderer import render_backyard


def grayscale_art():
    image = Image.new("L", (400, 300), 255)
    draw = ImageDraw.Draw(image)
    for x in range(50, 350):
        draw.line((x, 50, x, 250), fill=60 + x//2)
    draw.rectangle((49, 49, 351, 251), outline=0, width=2)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_native_threshold_and_diffusion_are_distinct_and_keep_white_margins():
    source = grayscale_art()
    plates = [derivative(source, size=(386, 340), ink_style=style)
              for style in ("threshold", "floyd-steinberg")]
    assert all(p.mode == "1" and p.size == (386, 340) for p in plates)
    assert plates[0].tobytes() != plates[1].tobytes()
    assert plates[1].convert("L").crop((0, 0, 386, 20)).getextrema() == (255, 255)
    assert derivative(source, size=(386, 340)).tobytes() == plates[0].tobytes()


def test_style_changes_only_art_pixels_and_preserves_qr(tmp_path):
    from test_illustrations import NAME, catalog

    store = catalog(tmp_path)
    identifier = store.add_candidate(NAME, grayscale_art(), generation={"model": "test"})
    store.review(NAME, identifier, approve=True, reviewer="Test", notes="Synthetic only",
                 field_marks=True, license_checked=True, native_preview=True)
    day = replace(load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json"),
                  artwork_dir=store.root, artwork_ink_style="threshold")
    threshold = render_backyard(day)
    diffusion = render_backyard(replace(day, artwork_ink_style="floyd-steinberg"))
    bounds = ImageChops.difference(threshold.convert("L"), diffusion.convert("L")).getbbox()
    assert bounds is not None and bounds[0] >= 28 and bounds[1] >= 126
    assert bounds[2] <= 414 and bounds[3] <= 466
    assert zxingcpp.read_barcode(diffusion.convert("L")).text == day.qr_target


def test_unknown_style_and_empty_original_are_rejected():
    with pytest.raises(ValueError):
        derivative(grayscale_art(), ink_style="unknown")
    with pytest.raises(OSError):
        derivative(b"", ink_style="floyd-steinberg")
