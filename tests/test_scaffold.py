"""Checks for the deliberately minimal initial project scaffold."""

from pathlib import Path

from backyard_birds.config import DEFAULT_TIMEZONE, SCREEN_MODE, SCREEN_NAMES, SCREEN_SIZE


def test_trmnl_og_display_contract() -> None:
    assert SCREEN_SIZE == (800, 480)
    assert SCREEN_MODE == "1"
    assert SCREEN_NAMES == ("backyard", "activity", "field_guide")
    assert DEFAULT_TIMEZONE == "America/New_York"


def test_northern_flicker_fixture_is_present() -> None:
    import json

    fixture = Path(__file__).parents[1] / "fixtures" / "sample_day.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    assert data["featured"]["scientific_name"] == "Colaptes auratus"
    assert data["fixture_only"] is True
    assert len(data["hourly_detections"]) == 24
    assert data["detections_24h"] == sum(data["hourly_detections"])
