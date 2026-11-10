"""Historical register frequency is independent of today's recent rarity rule."""

from dataclasses import replace
from datetime import timedelta

import pytest

from backyard_birds.field_guide import uncommon_species
from backyard_birds.live import to_day
from backyard_birds.selection import evaluate


def retained_history():
    from test_selection import NEW, T0, event, history

    rows = [event(1, T0 - timedelta(days=40))]
    rows += [event(10 + i, T0 - timedelta(days=i + 1)) for i in range(20)]
    rows += [event(100, T0 - timedelta(days=5), NEW)]  # One older qualifying record.
    return history(rows)


def test_historical_single_record_gets_star_without_detection_or_confirmation_today():
    from test_selection import NEW, OLD, POLICY, ZONE, window

    history = retained_history()
    state = evaluate(history, None, POLICY, ZONE)
    entries = {e["scientific_name"]: e for e in state["decision"]["catalog"]}
    assert entries[NEW]["historical_uncommon"] is True
    assert entries[NEW]["recorded_days"] == 1
    assert entries[OLD]["historical_uncommon"] is False
    assert state["decision"]["uncommon"] == []  # Today's classification is unchanged.
    day = to_day(window(history), selection=state)
    assert NEW not in uncommon_species(day)  # Yard history is not a local rating.
    assert not day.rare and NEW not in {b.scientific_name for b in day.recent}
    assert uncommon_species(replace(day, stale=True)) == set()


@pytest.mark.parametrize("kind", ["low_confidence", "short_history", "few_dates", "discontinuous"])
def test_insufficient_historical_evidence_never_creates_a_star(kind):
    from test_selection import NEW, POLICY, T0, ZONE

    history = retained_history()
    records = list(history.detections)
    if kind == "low_confidence":
        records = [replace(r, confidence=0.5) if r.scientific_name == NEW else r for r in records]
    elif kind == "short_history":
        records = [r for r in records if r.timestamp > T0 - timedelta(days=30)]
    elif kind == "few_dates":
        records = [records[0], records[-1]]
    history = replace(history, detections=tuple(records))
    previous = evaluate(history, None, POLICY, ZONE) if kind == "discontinuous" else None
    if previous:
        previous["continuous"] = False
    state = evaluate(history, previous, POLICY, ZONE)
    entry = next(e for e in state["decision"]["catalog"] if e["scientific_name"] == NEW)
    assert entry["historical_uncommon"] is not True


def test_old_cached_catalog_without_new_fields_remains_readable_and_unmarked():
    from test_selection import POLICY, ZONE, window

    history = retained_history()
    state = evaluate(history, None, POLICY, ZONE)
    for entry in state["decision"]["catalog"]:
        entry.pop("historical_uncommon")
        entry.pop("recorded_days")
    assert uncommon_species(to_day(window(history), selection=state)) == set()


def test_historical_frequency_counts_days_not_duplicate_events_and_keeps_threshold():
    from test_selection import NEW, POLICY, T0, ZONE, event

    history = retained_history()
    rows = list(history.detections) + [event(101, T0 - timedelta(days=6), NEW)]
    rows += [event(200 + i, T0 - timedelta(days=5, minutes=i), NEW) for i in range(40)]
    state = evaluate(replace(history, detections=tuple(rows)), None, POLICY, ZONE)
    entry = next(e for e in state["decision"]["catalog"] if e["scientific_name"] == NEW)
    assert entry["recorded_days"] == 2 and entry["historical_uncommon"] is True
    rows += [event(300, T0 - timedelta(days=7), NEW)]
    state = evaluate(replace(history, detections=tuple(rows)), None, POLICY, ZONE)
    entry = next(e for e in state["decision"]["catalog"] if e["scientific_name"] == NEW)
    assert entry["recorded_days"] == 3 and entry["historical_uncommon"] is False


@pytest.mark.parametrize("confidence,expected", [(0.95, 1), (0.5, 0)])
def test_header_counts_historically_rare_species_heard_once_in_last_24h(confidence, expected):
    from test_selection import NEW, POLICY, T0, ZONE, event, window

    history = retained_history()
    history = replace(history, detections=history.detections + (
        event(500, T0 - timedelta(minutes=1), NEW, confidence),))
    state = evaluate(history, None, POLICY, ZONE)
    assert state["decision"]["uncommon"] == []  # No repeated burst required by the header.
    day = to_day(window(history), selection=state)
    assert day.rarity_assessed and len(day.rare) == expected
    assert len(to_day(window(history), selection=state, stale=True).rare) == 0
