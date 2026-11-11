"""Field Guide stars use the assessed backyard classification, not inferred rarity."""

from dataclasses import replace
from pathlib import Path

import pytest

from backyard_birds.field_guide import register_entries, render_field_guide, uncommon_species
from backyard_birds.fixture import load_fixture

FIXTURE = Path(__file__).parents[1] / "fixtures/sample_collection.json"


def test_assessed_uncommon_species_gets_star_and_common_species_does_not():
    day = replace(load_fixture(FIXTURE), sample_data=False, rarity_assessed=False, rare=())
    day = replace(day, catalog=(replace(day.catalog[0], uncommon_here=True),) + day.catalog[1:])
    entries = register_entries(day)
    day = replace(day, species_ratings={entries[0].bird.scientific_name: 'rare'})
    assert entries[0].bird.scientific_name in uncommon_species(day)
    image = render_field_guide(day).convert("L")
    plain = render_field_guide(replace(day, species_ratings={})).convert("L")
    assert image.crop((44, 220, 386, 242)).tobytes() != plain.crop((44, 220, 386, 242)).tobytes()
    assert image.crop((44, 263, 386, 285)).tobytes() == plain.crop((44, 263, 386, 285)).tobytes()


@pytest.mark.parametrize("state", ["stale", "unassessed", "empty"])
def test_stale_unassessed_or_empty_classification_does_not_mark_a_species(state):
    day = replace(load_fixture(FIXTURE), sample_data=False)
    day = replace(day, catalog=tuple(replace(e, uncommon_here=None) for e in day.catalog))
    if state == "stale":
        day = replace(day, stale=True,
                      catalog=tuple(replace(e, uncommon_here=True) for e in day.catalog))
    elif state == "empty":
        day = replace(day, catalog=())
    assert uncommon_species(day) == set()
    assert render_field_guide(day).convert("L").crop((28, 220, 43, 240)).getextrema() == (255, 255)


def test_legend_uses_inline_glyphs(monkeypatch):
    from backyard_birds import field_guide
    captured = []
    original = field_guide.text_box
    def capture(*args, **kwargs):
        result = original(*args, **kwargs)
        if kwargs.get("rarity"):
            captured.extend(result)
        return result
    monkeypatch.setattr(field_guide, "text_box", capture)
    render_field_guide(load_fixture(FIXTURE))
    assert "Rare ☆" in captured
    assert "Very rare ★" in captured
