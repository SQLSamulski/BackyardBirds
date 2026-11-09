"""Recently Heard uses local AM/PM clocks, independent of full observation stamps."""

from dataclasses import replace
from pathlib import Path

import pytest

from backyard_birds.activity import render_activity
from backyard_birds.fixture import load_fixture
from backyard_birds.presentation import recent_time
from backyard_birds.renderer import render_backyard


@pytest.mark.parametrize("label,expected", [
    ("Nov 8, 5:22 PM EST", "5:22 PM"), ("10:42 AM", "10:42 AM"),
    ("Nov 8, 12:00 AM EST", "12:00 AM"), ("Nov 8, 12:00 PM EST", "12:00 PM"),
    ("Nov 1, 1:30 AM EDT", "1:30 AM"), ("Nov 1, 1:30 AM EST", "1:30 AM"),
    ("", "Time unavailable"), ("Nov 8", "Time unavailable"),
    ("25:10 PM", "Time unavailable"), ("9:75 AM", "Time unavailable"),
])
def test_compact_recent_time(label, expected):
    assert recent_time(label) == expected


@pytest.mark.parametrize("render", [render_backyard, render_activity])
def test_recent_rows_drop_date_and_zone_without_changing_observation_labels(monkeypatch, render):
    from test_collection import collect_text

    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_collection.json")
    day = replace(day, sample_data=False,
                  recent=(replace(day.recent[0], detail="Nov 8, 5:22 PM EST"),
                          replace(day.recent[1], detail="Nov 8, 4:50 PM EST")))
    labels = collect_text(monkeypatch)
    render(day)
    assert "4:50 PM" in labels
    if render is render_backyard:
        assert "Nov 8, 5:22 PM" in labels  # Main Last heard retains date, without zone.
