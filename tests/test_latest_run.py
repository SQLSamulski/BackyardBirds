"""The main latest-bird observation uses the same run grouping as the sidebar."""

from dataclasses import replace
from pathlib import Path

import pytest

from backyard_birds.fixture import Bird, load_fixture
from backyard_birds.recent import last_heard_label, recent_species
from backyard_birds.renderer import render_backyard


@pytest.mark.parametrize("start,end,expected", [
    ("Nov 8, 5:21 PM EST", "Nov 8, 5:24 PM EST", "Nov 8, 5:21–5:24 PM ×2"),
    ("Nov 7, 11:59 PM EST", "Nov 8, 12:01 AM EST",
     "Nov 7, 11:59 PM–Nov 8, 12:01 AM ×2"),
    ("Nov 1, 1:30 AM EDT", "Nov 1, 1:40 AM EST",
     "Nov 1, 1:30–1:40 AM ×2"),
])
def test_main_run_retains_date_and_count_without_zone(start, end, expected):
    bird = Bird("American Crow", "Corvus brachyrhynchos", end, start, 2)
    assert last_heard_label(bird) == expected


def test_latest_run_stops_at_other_species_and_renders_complete_label(monkeypatch):
    from test_collection import collect_text

    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    latest = replace(day.featured, detail="Nov 8, 5:24 PM EST")
    previous = replace(latest, detail="Nov 8, 5:21 PM EST")
    other = Bird("American Crow", "Corvus brachyrhynchos", "Nov 8, 5:20 PM EST")
    day = replace(day, recent=(latest, previous, other, previous))
    run = recent_species(day.recent, limit=1)[0]
    assert run.event_count == 2
    assert day.featured.scientific_name == run.scientific_name
    labels = collect_text(monkeypatch)
    render_backyard(day)
    label = last_heard_label(run)
    assert " ".join(labels[label]) == label


def test_single_observation_keeps_date_and_time_without_zone():
    bird = Bird("Crow", "Corvus brachyrhynchos", "Nov 8, 5:24 PM EST")
    assert last_heard_label(bird) == "Nov 8, 5:24 PM"
