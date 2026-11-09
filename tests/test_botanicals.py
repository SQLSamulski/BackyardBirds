"""Seasonal decoration is deterministic, optional and confined to E1003 whitespace."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from backyard_birds.botanicals import draw_botanical, season_for
from backyard_birds.fixture import Bird, load_fixture
from backyard_birds.native_dashboard import render_native_dashboard


@pytest.fixture
def day():
    return load_fixture(Path("fixtures/sample_collection.json"))


@pytest.mark.parametrize("month,expected", [(1, "winter"), (2, "winter"), (3, "spring"),
    (5, "spring"), (6, "summer"), (8, "summer"), (9, "autumn"), (11, "autumn"),
    (12, "winter")])
def test_calendar_seasons_and_packaged_masters(day, month, expected):
    day = replace(day, date=date(2026, month, 15), as_of=None)
    assert season_for(day) == expected
    page = Image.new("RGB", (800, 200), "white")
    assert draw_botanical(page, day, (20, 20, 780, 180))
    assert page.convert("L").getextrema()[0] < 200


def test_local_month_boundary_not_execution_clock(day):
    day = replace(day, as_of=datetime(2026, 12, 1, 1, tzinfo=UTC), timezone="America/New_York")
    assert season_for(day) == "autumn"  # Still November 30 at home.


def test_missing_or_invalid_asset_leaves_paper_untouched(day, tmp_path):
    for root in (tmp_path / "missing", tmp_path):
        page = Image.new("RGB", (800, 200), "white")
        before = page.tobytes()
        assert not draw_botanical(page, day, (20, 20, 780, 180), root=root)
        assert page.tobytes() == before


def test_decorations_never_paint_over_existing_ink_or_its_clearance(day):
    page = Image.new("RGB", (800, 200), "white")
    page.putpixel((15, 50), (0, 0, 0))  # Outside box, inside its 8px clearance.
    before = page.tobytes()
    assert not draw_botanical(page, day, (20, 20, 780, 180))
    assert page.tobytes() == before


def test_modified_master_fails_hash_check(day, tmp_path):
    season = season_for(day)
    Image.new("RGB", (800, 200), "black").save(tmp_path / f"{season}.png")
    (tmp_path / "provenance.json").write_text(json.dumps({
        "seasons": {season: {"variants": [{"file": f"{season}.png",
                                           "sha256": "incorrect"}]}}}))
    page = Image.new("RGB", (800, 200), "white")
    assert not draw_botanical(page, day, (20, 20, 780, 180), root=tmp_path)
    assert page.getextrema() == ((255, 255),)*3


@pytest.mark.parametrize("screen,allowed", [
    ("activity", ((950, 316, 1370, 430),)),
    ("field_guide", ((960, 1208, 1370, 1340),)),
])
def test_native_decoration_changes_only_reserved_paper(day, monkeypatch, screen, allowed):
    day = replace(day, featured=Bird("White-throated Sparrow", "Zonotrichia albicollis"))
    decorated = render_native_dashboard(day, screen)
    monkeypatch.setattr("backyard_birds.native_dashboard.draw_botanical", lambda *a: False)
    plain = render_native_dashboard(day, screen)
    difference = ImageChops.difference(decorated, plain)
    assert difference.getbbox() is not None
    for box in allowed:
        difference.paste(0, box)
    assert difference.getbbox() is None  # Bird, text, charts, frames and QR are identical.


def test_backyard_never_requests_botanical_art(day, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Backyard must not request a botanical decoration")

    monkeypatch.setattr("backyard_birds.native_dashboard.draw_botanical", forbidden)
    render_native_dashboard(day, "backyard")
