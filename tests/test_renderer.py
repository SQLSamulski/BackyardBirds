"""M1 acceptance checks against real raster output and an independent QR reader."""

import json
import socket
import sys
from dataclasses import replace
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image, ImageDraw

from backyard_birds.__main__ import main
from backyard_birds.fixture import load_fixture
from backyard_birds.qr import make_qr
from backyard_birds.renderer import render_backyard, save_png
from backyard_birds.typography import font, lines, text_box

FIXTURE = Path(__file__).parents[1] / "fixtures" / "sample_day.json"


def test_png_contract_and_determinism(tmp_path):
    day = load_fixture(FIXTURE)
    first, second = tmp_path / "first.png", tmp_path / "second.png"
    save_png(day, first)
    save_png(day, second)
    with Image.open(first) as image:
        assert image.format == "PNG"
        assert image.size == (800, 480)
        assert image.mode == "1"
        assert image.getpixel((0, 0)) == 255
        result = zxingcpp.read_barcode(image.convert("L"))
        assert result is not None
        assert result.text == day.qr_target
    assert first.read_bytes() == second.read_bytes()


def test_qr_integer_scale_and_quiet_zone():
    day = load_fixture(FIXTURE)
    qr = make_qr(day.qr_target, 128)
    assert qr.width >= 110
    # At least four modules at the minimum three-pixel scale on each side.
    for region in [(0, 0, qr.width, 12), (0, 0, 12, qr.height),
                   (0, qr.height - 12, qr.width, qr.height),
                   (qr.width - 12, 0, qr.width, qr.height)]:
        assert qr.crop(region).getextrema() == (255, 255)
    assert zxingcpp.read_barcode(qr.convert("L")).text == day.qr_target


def test_oversized_qr_rejected():
    with pytest.raises(ValueError, match="too long"):
        make_qr("https://example.invalid/" + "abcdef0123456789" * 100)


def test_cli_completely_offline(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("offline rendering attempted network access")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    output = tmp_path / "nested" / "backyard.png"
    monkeypatch.setattr(sys, "argv", ["backyard_birds", "render", "--screen", "backyard",
                                    "--fixture", str(FIXTURE), "--output", str(output)])
    main()
    assert output.exists()


def test_missing_art_and_empty_collections(monkeypatch):
    day = replace(load_fixture(FIXTURE), recent=(), rare=(), hourly=(0,) * 24, species=0)
    labels = []
    import backyard_birds.renderer as renderer
    monkeypatch.setattr(renderer, "bundled_illustration", lambda _, **kwargs: None)

    original = renderer.text_box

    def capture(draw, text, *args, **kwargs):
        labels.append(text)
        return original(draw, text, *args, **kwargs)

    monkeypatch.setattr(renderer, "text_box", capture)
    monkeypatch.setattr("backyard_birds.components.text_box", capture)
    image = render_backyard(day)
    assert "Illustration pending" not in labels
    assert "No recent detections" in labels
    assert "Latest bird heard" in labels
    assert "HOUSE STUDY" not in labels
    assert image.convert("L").crop((29, 177, 225, 298)).getextrema() == (0, 255)


def test_missing_house_study_uses_explicit_placeholder(monkeypatch):
    import backyard_birds.artwork as artwork
    import backyard_birds.renderer as renderer

    monkeypatch.setattr(artwork, "HOUSE_STUDY", Path("missing-house-study.png"))
    monkeypatch.setattr(artwork, "HOUSE_ILLUSTRATION", Path("missing-property-engraving.png"))
    original = renderer.text_box
    labels = []

    def capture(draw, text, *args, **kwargs):
        labels.append(text)
        return original(draw, text, *args, **kwargs)

    monkeypatch.setattr(renderer, "text_box", capture)
    monkeypatch.setattr("backyard_birds.components.text_box", capture)
    assert artwork.house_study() is None
    assert render_backyard(load_fixture(FIXTURE)).size == (800, 480)
    assert "HOUSE ART" in labels
    assert "placeholder" in labels


def test_sample_content_fits_in_full(monkeypatch):
    import backyard_birds.renderer as renderer

    original = renderer.text_box
    displayed = {}

    def capture(draw, text, *args, **kwargs):
        result = original(draw, text, *args, **kwargs)
        displayed[text] = result
        return result

    monkeypatch.setattr(renderer, "text_box", capture)
    monkeypatch.setattr("backyard_birds.components.text_box", capture)
    day = load_fixture(FIXTURE)
    render_backyard(day)
    assert day.fact in displayed
    assert day.featured.common_name in displayed
    assert day.featured.scientific_name in displayed
    assert all("…" not in line for result in displayed.values() for line in result)


def test_backyard_is_a_latest_bird_portrait_without_an_activity_chart(monkeypatch):
    from test_collection import collect_text

    labels = collect_text(monkeypatch)
    render_backyard(load_fixture(FIXTURE))
    assert "Latest bird heard" in labels and "Field notes" in labels
    assert "24-hour activity" not in labels and "Bird of the day" not in labels
    assert "ART REVIEW" not in " ".join(labels)


@pytest.mark.parametrize("text", [
    "Yellow-bellied Sapsucker", "Very long species name " * 20,
    "ScientificNameWithoutSpaces" * 15,
    "Wednesday November 7 2026 America/New_York " * 10,
])
def test_text_stays_inside_box(text):
    image = Image.new("L", (400, 150), 255)
    box = (30, 20, 274, 110)
    displayed = text_box(ImageDraw.Draw(image), text, box, 22, "serif")
    ink = image.point(lambda p: 255 - p).getbbox()
    assert displayed
    assert ink is not None
    assert ink[0] >= box[0] and ink[1] >= box[1]
    assert ink[2] <= box[2] and ink[3] <= box[3]
    assert all(font(14, "serif").getlength(line) <= 244 for line in displayed)
    assert all(word in text.split() for line in lines(text, font(14), 244)
               for word in line.split())


@pytest.mark.parametrize("name", ["White-throated Sparrow", "Yellow-bellied Sapsucker",
                                "Red-bellied Woodpecker", "Corvus brachyrhynchos"])
def test_species_names_shrink_before_splitting_words(name):
    image = Image.new("L", (800, 480), 255)
    displayed = text_box(ImageDraw.Draw(image), name, (440, 157, 604, 221), 29, "serif")
    assert " ".join(displayed) == name
    assert all(word in name.split() for line in displayed for word in line.split())
    assert image.point(lambda p: 255-p).getbbox()[2] <= 604


def test_long_species_screen_keeps_qr_and_margins():
    day = load_fixture(FIXTURE)
    long_bird = replace(day.featured, common_name="Long species name " * 20,
                        scientific_name="LongScientificName" * 20)
    image = render_backyard(replace(day, featured=long_bird, recent=(long_bird,) * 3))
    assert zxingcpp.read_barcode(image.convert("L")).text == day.qr_target
    assert image.convert("L").crop((790, 0, 800, 480)).getextrema() == (255, 255)


@pytest.mark.parametrize(("key", "value"), [
    ("hourly_detections", [1] * 23), ("hourly_detections", [-1] * 24),
    ("hourly_detections", [True] * 24), ("detections_24h", 999),
    ("fixture_only", False), ("species_24h", -1),
    ("qr_target", "javascript:alert(1)"),
    ("qr_target", "https://user:password@example.invalid/"),
    ("timezone", "No/Such_Zone"), ("featured", {}),
])
def test_invalid_fixture_rejected(tmp_path, key, value):
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data[key] = value
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        load_fixture(path)


def test_cli_error_preserves_previous_image(monkeypatch, tmp_path, capsys):
    fixture = tmp_path / "invalid.json"
    fixture.write_text("{broken", encoding="utf-8")
    output = tmp_path / "existing.png"
    output.write_bytes(b"previous output")
    monkeypatch.setattr(sys, "argv", ["backyard_birds", "render", "--fixture", str(fixture),
                                    "--output", str(output)])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
    assert "Render failed" in capsys.readouterr().err
    assert output.read_bytes() == b"previous output"
