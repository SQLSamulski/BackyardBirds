"""Field Guide stars use the assessed backyard classification, not inferred rarity."""

from dataclasses import replace
from pathlib import Path

import pytest

from backyard_birds.field_guide import register_entries, render_field_guide, uncommon_species
from backyard_birds.fixture import load_fixture

FIXTURE = Path(__file__).parents[1] / "fixtures/sample_collection.json"


def test_assessed_uncommon_species_gets_star_and_common_species_does_not():
    day = replace(load_fixture(FIXTURE), sample_data=False, rarity_assessed=True)
    entries = register_entries(day)
    assert entries[0].bird.scientific_name in uncommon_species(day)
    image = render_field_guide(day).convert("L")
    assert image.crop((28, 220, 43, 240)).getextrema() == (0, 255)
    assert image.crop((28, 263, 43, 283)).getextrema() == (255, 255)


@pytest.mark.parametrize("overrides", [{"stale": True}, {"rarity_assessed": False},
                                       {"rare": ()}])
def test_stale_unassessed_or_empty_classification_does_not_mark_a_species(overrides):
    day = replace(load_fixture(FIXTURE), sample_data=False, rarity_assessed=True)
    day = replace(day, **overrides)
    assert uncommon_species(day) == set()
    assert render_field_guide(day).convert("L").crop((28, 220, 43, 240)).getextrema() == (255, 255)
