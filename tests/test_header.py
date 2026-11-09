"""Header branding, observation status and bounded summary typography."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from backyard_birds.components import draw_header
from backyard_birds.fixture import load_fixture


@pytest.mark.parametrize("case", ["normal", "empty", "stale", "large", "unknown"])
def test_header_content_fits_and_keeps_observation_semantics(monkeypatch, case):
    import backyard_birds.components as components

    day = replace(load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json"),
                  as_of=datetime(2026, 11, 9, 2, 7, tzinfo=UTC), sample_data=False,
                  rarity_assessed=True)
    if case == "empty":
        day = replace(day, hourly=(0,) * 24, species=0, rare=())
    elif case == "stale":
        day = replace(day, stale=True)
    elif case == "large":
        day = replace(day, hourly=(41666,) * 24, species=1234)
    elif case == "unknown":
        day = replace(day, rarity_assessed=False)
    original = components.text_box
    labels = {}

    def capture(draw, value, box, *args, **kwargs):
        result = original(draw, value, box, *args, **kwargs)
        assert " ".join(result) == value
        mask = Image.new("L", (800, 480), 255)
        original(ImageDraw.Draw(mask), value, box, *args, **kwargs)
        ink = mask.point(lambda p: 255 - p).getbbox()
        assert ink is not None
        # Italic swashes can extend up to two pixels beyond their advance width.
        assert ink[0] >= box[0] - 2 and ink[1] >= box[1]
        assert ink[2] <= box[2] + 2 and ink[3] <= box[3]
        labels[value] = box
        return result

    monkeypatch.setattr(components, "text_box", capture)
    image = Image.new("1", (800, 480), 1)
    draw_header(image, day)
    assert "Our Backyard Birds" in labels
    assert "A living field guide to the birds around our home." in labels
    status = "Last available · STALE" if day.stale else "Updated"
    stamp = f"{status} · Nov 8, 2026 · 9:07 PM EST"
    assert stamp in labels  # UTC next day; station still Sunday evening.
    assert labels[stamp][2] <= 378  # Date stays with update, away from statistics.
    assert str(sum(day.hourly)) in labels
    if case == "unknown":
        assert "unknown" in labels
    else:
        assert "rare" in labels and labels["24h"][0] >= 728
    # Shared header cannot paint over any screen's content, which starts at y=114.
    assert image.convert("L").crop((0, 107, 800, 480)).getextrema() == (255, 255)


@pytest.mark.parametrize("broken", ["missing", "corrupt"])
def test_property_art_falls_back_to_labeled_study(monkeypatch, tmp_path, broken):
    from test_collection import collect_text

    import backyard_birds.artwork as artwork

    path = tmp_path / "property.png"
    if broken == "corrupt":
        path.write_bytes(b"invalid image")
    monkeypatch.setattr(artwork, "HOUSE_ILLUSTRATION", path)
    labels = collect_text(monkeypatch)
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    image = Image.new("1", (800, 480), 1)
    draw_header(image, day)
    assert "HOUSE STUDY" in labels


def test_property_art_uses_full_resolution_master_at_enlarged_native_size():
    from backyard_birds.artwork import house_illustration

    image = house_illustration()
    assert image is not None and image.mode == "1" and image.size == (208, 104)
    assert image.getextrema() == (0, 255)
