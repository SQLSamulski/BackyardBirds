"""Reader language, independent species study, and complete AM/PM display labels."""

import re
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from backyard_birds.accounts import SPECIES_FACTS, STUDY_NOTES
from backyard_birds.field_guide import featured_entry, register_entries, render_field_guide
from backyard_birds.fixture import Bird, load_fixture
from backyard_birds.presentation import clock_time, field_stamp


@pytest.mark.parametrize("hour,expected", [(0, "12:07 AM"), (1, "1:07 AM"),
                                           (11, "11:07 AM"), (12, "12:07 PM"),
                                           (15, "3:07 PM"), (23, "11:07 PM")])
def test_midnight_noon_and_afternoon_are_unambiguous(hour, expected):
    instant = datetime(2026, 11, 8, hour, 7, tzinfo=UTC)
    assert clock_time(instant) == expected
    assert field_stamp(instant) == f"Nov 8, {expected} UTC"


def test_every_displayed_clock_in_all_layouts_uses_am_or_pm(monkeypatch):
    from test_collection import FIXTURE, SCREENS, collect_text

    day = load_fixture(FIXTURE)
    labels = collect_text(monkeypatch)
    for render in SCREENS.values():
        render(day)
    for label in labels:
        for match in re.finditer(r"\b(\d{1,2}):\d{2}", label):
            assert 1 <= int(match.group(1)) <= 12
            assert re.match(r" (AM|PM)\b", label[match.end():]), label


def test_field_guide_is_a_register_not_a_second_backyard_portrait(monkeypatch):
    from test_collection import FIXTURE, collect_text

    day = replace(load_fixture(FIXTURE), catalog_history=True, sample_data=False)
    labels = collect_text(monkeypatch)
    render_field_guide(day)
    assert "First recorded" in labels and "Last heard" in labels
    assert "Species study" in labels
    assert "All species included; rarity is assessed separately." in labels
    assert "First recorded: earliest available record, not first visit." in labels
    assert not any("Retained" in label or "cached" in label or "sound events" in label
                   or "Illustration pending" in label for label in labels)
    study = featured_entry(day)
    assert study.bird.scientific_name != day.featured.scientific_name
    assert featured_entry(day) == study
    assert register_entries(day)[0].recorded_since == max(e.recorded_since for e in day.catalog)


@pytest.mark.parametrize("scientific", STUDY_NOTES)
def test_species_notes_fit_without_broken_name_words(monkeypatch, scientific):
    from test_collection import FIXTURE, collect_text

    names = {"Corvus brachyrhynchos": "American Crow", "Corvus ossifragus": "Fish Crow",
             "Colaptes auratus": "Northern Flicker", "Thryothorus ludovicianus": "Carolina Wren",
             "Melanerpes carolinus": "Red-bellied Woodpecker",
             "Pipilo erythrophthalmus": "Eastern Towhee", "Dryobates pubescens": "Downy Woodpecker",
             "Picoides pubescens": "Downy Woodpecker",
             "Zonotrichia albicollis": "White-throated Sparrow",
             "Sphyrapicus varius": "Yellow-bellied Sapsucker"}
    day = load_fixture(FIXTURE)
    bird = Bird(names[scientific], scientific)
    entry = replace(day.catalog[0], bird=bird, fact=SPECIES_FACTS[scientific])
    day = replace(day, catalog=(entry,), guide_feature=scientific)
    labels = collect_text(monkeypatch)
    render_field_guide(day)
    assert " ".join(labels[bird.common_name]) == bird.common_name
    assert " ".join(labels[STUDY_NOTES[scientific]]) == STUDY_NOTES[scientific]
    assert all("…" not in line for result in labels.values() for line in result)
