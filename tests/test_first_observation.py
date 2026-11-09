"""Reviewed new records receive the first-observation treatment without false novelty."""

from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from PIL import ImageChops

from backyard_birds.fixture import load_fixture
from backyard_birds.live import to_day
from backyard_birds.renderer import render_backyard


@pytest.mark.parametrize("mode", ["approved", "unreviewed", "stale", "expired", "discontinuous"])
def test_first_observation_requires_valid_reviewed_current_discovery(mode):
    from test_selection import NEW, approve_state, candidate, window

    history, state = candidate()
    if mode != "unreviewed":
        state = approve_state(state)
    if mode == "discontinuous":
        state["continuous"] = False
    now = history.as_of + timedelta(hours=25) if mode == "expired" else history.as_of
    day = to_day(window(history), selection=state, stale=mode == "stale", clock=now)
    assert day.featured.scientific_name == NEW
    assert day.first_observation == (mode == "approved")


def test_known_bird_bootstrap_never_becomes_first_observation():
    from test_selection import POLICY, ZONE, candidate, window

    from backyard_birds.selection import evaluate

    history, _ = candidate()
    state = evaluate(history, None, POLICY, ZONE)
    assert not to_day(window(history), selection=state).first_observation


def test_special_border_preserves_full_art_and_labels_the_new_record(monkeypatch):
    from test_collection import collect_text

    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    normal = render_backyard(day)
    labels = collect_text(monkeypatch)
    marked = render_backyard(replace(day, first_observation=True))
    assert "First Observation" in labels and "Recorded" in labels
    assert "Latest bird heard" not in labels
    box = (28, 126, 414, 466)
    assert ImageChops.difference(normal.crop(box), marked.crop(box)).getbbox() is None
    assert marked.getpixel((24, 130)) == marked.getpixel((26, 130)) == 0
    labels.clear()
    render_backyard(replace(day, first_observation=True, stale=True))
    assert "First Observation" not in labels and "Latest bird heard" in labels
