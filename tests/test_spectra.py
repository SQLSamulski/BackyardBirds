"""Native codes, reference behavior, clean paper and binary export round trips."""

import struct
from dataclasses import replace

import pytest
from PIL import Image, ImageDraw

from backyard_birds.spectra import (
    BAYER,
    CODES,
    METHODS,
    PALETTE,
    ColorSettings,
    indexed_image,
    packed_pixels,
    quantize,
    write_bmp4,
)


@pytest.mark.parametrize("method", METHODS)
def test_palette_exact_colors_are_idempotent(method):
    image = indexed_image(bytes(CODES*8), (12, 4))
    result = quantize(image, ColorSettings(method=method, seeed_compatible=True))
    assert result.tobytes() == image.tobytes()


def test_seeed_palette_bayer_and_nearest_are_explicit():
    assert CODES == (0, 2, 6, 11, 13, 15)
    assert BAYER[0] == (0, 48, 12, 60, 3, 51, 15, 63)
    assert BAYER[1] == (32, 16, 44, 28, 35, 19, 47, 31)
    source = Image.new("RGB", (6, 1))
    for i, color in enumerate(PALETTE):
        source.putpixel((i, 0), color)
    assert quantize(source, ColorSettings(method="none", seeed_compatible=True)).tobytes() == bytes(
        CODES)


@pytest.mark.parametrize("method", METHODS)
def test_paper_and_text_masks_are_not_color_dithered(method):
    source = Image.new("RGB", (32, 24), "white")
    draw = ImageDraw.Draw(source)
    draw.rectangle((0, 0, 15, 12), fill=(110, 120, 65))
    draw.rectangle((4, 18, 20, 19), fill="black")
    mask = Image.new("L", source.size)
    ImageDraw.Draw(mask).rectangle((0, 16, 31, 23), fill=255)
    result = quantize(source, ColorSettings(method=method, brightness=.8), protect=mask)
    assert result.getpixel((31, 0)) == 0
    assert result.getpixel((4, 18)) == 15
    assert set(result.crop((0, 16, 32, 24)).tobytes()) <= {0, 15}


@pytest.mark.parametrize("method", METHODS)
def test_warm_gray_neutral_and_bright_yellow_survive(method):
    gray = quantize(Image.new("RGB", (24, 24), (140, 130, 118)), ColorSettings(method=method))
    assert set(gray.tobytes()) <= {0, 15}
    yellow = quantize(Image.new("RGB", (4, 4), PALETTE[3]), ColorSettings(method=method))
    assert set(yellow.tobytes()) == {0xB}


def test_bmp4_packing_palette_orientation_and_row_padding(tmp_path):
    image = indexed_image(bytes((0, 2, 6, 11, 13, 15, 15, 13, 11, 6, 2, 0)), (6, 2))
    assert packed_pixels(image)[:3] == bytes((0x02, 0x6B, 0xDF))
    path = tmp_path / "native.bmp"
    write_bmp4(image, path)
    value = path.read_bytes()
    assert struct.unpack_from("<H", value, 28)[0] == 4
    assert struct.unpack_from("<I", value, 30)[0] == 0  # BI_RGB, never RLE.
    assert struct.unpack_from("<I", value, 10)[0] == 118
    assert value[118:122] == bytes((0xFD, 0xB6, 0x20, 0))  # Bottom row, aligned to four bytes.
    with Image.open(path) as decoded:
        assert decoded.convert("RGB").tobytes() == image.convert("RGB").tobytes()


def test_panel_payload_memory_and_invalid_inputs():
    image = indexed_image(bytes([0])*(1200*1600), (1200, 1600))
    assert len(packed_pixels(image)) == 960_000
    with pytest.raises(ValueError):
        quantize(image, ColorSettings(gamma=0))
    with pytest.raises(ValueError):
        quantize(image, ColorSettings(seeed_compatible=True, gamma=.9))
    with pytest.raises(ValueError):
        quantize(image, protect=Image.new("L", (2, 2)))
    with pytest.raises(ValueError):
        packed_pixels(indexed_image(bytes([0])*3, (3, 1)))


def test_diffusion_variants_are_deterministic_and_distinct():
    gradient = Image.linear_gradient("L").resize((32, 32)).convert("RGB")
    results = []
    for method in METHODS:
        settings = ColorSettings(method=method)
        one = quantize(gradient, settings)
        assert quantize(gradient, settings).tobytes() == one.tobytes()
        results.append(one.tobytes())
    assert len(set(results)) >= 4
    with pytest.raises(ValueError):
        replace(ColorSettings(), strength=2).validate()
