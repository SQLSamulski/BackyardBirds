"""Native output contracts and full-master rendering, independent of LAN/hardware."""

import hashlib
from dataclasses import replace
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.activity import render_activity
from backyard_birds.field_guide import render_field_guide
from backyard_birds.fixture import Bird, load_fixture
from backyard_birds.native_art import dashboard_master, fit_master
from backyard_birds.native_dashboard import NativePage
from backyard_birds.profiles import PROFILES, SIX_COLORS, grayscale, six_color, validate_output
from backyard_birds.renderer import render_backyard, save_png


@pytest.fixture
def day():
    return load_fixture(Path("fixtures/sample_collection.json"))


@pytest.mark.parametrize("profile", ("trmnl_og", "seeed_e1003"))
@pytest.mark.parametrize("screen", ("backyard", "activity", "field_guide"))
def test_native_dashboard_contracts(day, tmp_path, profile, screen):
    output = tmp_path / "page.png"
    save_png(day, output, screen, profile=profile)
    with Image.open(output) as image:
        validate_output(image, profile)
        results = zxingcpp.read_barcodes(image)
        assert len(results) == 1
        assert results[0].text.startswith("http")


@pytest.mark.parametrize("screen,renderer", (("backyard", render_backyard),
                                            ("activity", render_activity),
                                            ("field_guide", render_field_guide)))
def test_legacy_default_pixels_unchanged(day, tmp_path, screen, renderer):
    output = tmp_path / "og.png"
    save_png(day, output, screen)
    with Image.open(output) as image:
        assert image.mode == "1"
        assert image.tobytes() == renderer(day).tobytes()


# Updated for the location-based Notable header, using the synthetic portrait fixture.
# Activity was recaptured after visual review against unchanged main (dd147ae)
# and the November renderer (5db2c16); both produce the same pixel fingerprint.
@pytest.mark.parametrize("screen,expected", (
    ("backyard", "8f864f069ad8f69b44b70b13cdafcd9efb6412781966cba52c5c6b9204e8d68d"),
    ("activity", "d9281c41516bafa48d82158c3e0f1f8179ed3d6a1156fa0cf8047c7dd26f7731"),
    ("field_guide", "0977649740c2d7ebe896082ec82f28c91091028f68795a14fcb23a989dd3d786"),
))
def test_og_pixel_goldens_match_approved_renderer(tmp_path, screen, expected):
    day = load_fixture(Path("fixtures/sample_portrait_day.json"))
    path = tmp_path / "og.png"
    save_png(day, path, screen)
    with Image.open(path) as image:
        assert hashlib.sha256(image.tobytes()).hexdigest() == expected


@pytest.mark.parametrize("empty", (False, True))
@pytest.mark.parametrize("screen", ("backyard", "activity", "field_guide"))
def test_native_empty_stale_and_long_names(day, tmp_path, screen, empty):
    day = replace(day, stale=True,
                  featured=Bird("White-throated Sparrow", "Zonotrichia albicollis"),
                  recent=() if empty else day.recent, catalog=() if empty else day.catalog,
                  activity_species=() if empty else day.activity_species)
    save_png(day, tmp_path / "page.png", screen, profile="seeed_e1003")


def test_native_name_wrap_does_not_split_hyphenated_word():
    page = NativePage((700, 300))
    result = page.text("White-throated Sparrow", (10, 10, 380, 250), 70, "serif", 30)
    assert "White-throated" in " ".join(result)
    assert all(line not in ("White-", "throated") for line in result)


def test_original_master_and_no_thumbnail_upscale():
    master = dashboard_master("Zonotrichia albicollis")
    assert master and master.width >= 1024
    with pytest.raises(ValueError, match="full-resolution"):
        fit_master(Image.new("1", (386, 340)), (830, 990))


def test_profile_layout_restrictions(day, tmp_path):
    with pytest.raises(ValueError):
        save_png(day, tmp_path / "bad.png", "activity", profile="seeed_e1004")
    assert sum(len(p.screens) for p in PROFILES.values()) == 7


def test_color_quantization_and_validator():
    image = Image.linear_gradient("L").resize((1200, 1600)).convert("RGB")
    colors = six_color(image)
    validate_output(colors, "seeed_e1004")
    assert {color for _, color in colors.convert("RGB").getcolors(1200*1600)} <= set(SIX_COLORS)
    assert {color for _, color in colors.convert("RGB").getcolors(1200*1600)} <= {
        (0, 0, 0), (255, 255, 255)}  # Neutral engraving must not acquire colored dots.
    gray = grayscale(image.resize((1872, 1404)))
    validate_output(gray, "seeed_e1003")
    assert len(set(gray.tobytes())) == 16


def test_actual_empty_live_day(day, tmp_path):
    empty = replace(day, sample_data=False, featured=Bird("No sound events", ""),
                    recent=(), activity_species=(), catalog=(), hourly=(0,)*24, species=0)
    for screen in ("backyard", "activity", "field_guide"):
        save_png(empty, tmp_path / f"{screen}.png", screen, profile="seeed_e1003")
