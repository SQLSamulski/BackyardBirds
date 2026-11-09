"""UTC selection, expiry, fair priority and failure isolation for the art display."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from backyard_birds.art_rotation import (
    RotationState,
    commit_rotation,
    eligible_species,
    identity,
    next_species,
)
from backyard_birds.birdnet import Detection

NOW = datetime(2026, 11, 9, 16, tzinfo=UTC)


def record(name="Zonotrichia albicollis", offset=1, identifier=1):
    return Detection(identifier, NOW-timedelta(minutes=offset), name, name, .95)


def test_deduplicate_aliases_expiry_future_and_historical_rarity():
    records = (record(), record(offset=2, identifier=2), record("Picoides pubescens"),
               record("Dryobates pubescens", identifier=3), record("Anas crecca", 1441),
               record("Corvus brachyrhynchos", -1))
    pool = eligible_species(records, NOW, {"Anas crecca", "Picoides pubescens"})
    assert len(pool) == 2
    assert pool[0].rare and pool[0].scientific_name == "Dryobates pubescens"
    assert all(b.scientific_name != "Anas crecca" for b in pool)


@pytest.mark.parametrize("minutes", (15, 20))
def test_rare_first_fair_cycle_and_due_slots(minutes):
    pool = eligible_species((record(), record("Corvus brachyrhynchos")), NOW,
                            {"Zonotrichia albicollis"})
    state = RotationState()
    bird, reason = next_species(pool, state, NOW, minutes=minutes)
    assert reason == "ready" and bird.rare
    state = commit_rotation(state, bird, NOW, "first", pool)
    assert next_species(pool, state, NOW+timedelta(minutes=minutes-1),
                        minutes=minutes)[1] == "not_due"
    bird, _ = next_species(pool, state, NOW+timedelta(minutes=minutes), minutes=minutes)
    assert not bird.rare
    state = commit_rotation(state, bird, NOW+timedelta(minutes=minutes), "second", pool)
    bird, _ = next_species(pool, state, NOW+timedelta(minutes=2*minutes), minutes=minutes)
    assert bird.rare


@pytest.mark.parametrize("flag,reason", (("stale", "stale"), ("busy", "busy")))
def test_hold_states(flag, reason):
    pool = eligible_species((record(),), NOW, set())
    assert next_species(pool, RotationState(), NOW, **{flag: True}) == (None, reason)
    assert next_species((), RotationState(), NOW)[1] == "empty"
    assert next_species(pool, RotationState(), NOW, available=set())[1] == "art_unavailable"


def test_single_species_and_duplicate_image_do_not_refresh():
    pool = eligible_species((record(),), NOW, set())
    state = commit_rotation(RotationState(), pool[0], NOW, "same", pool)
    assert next_species(pool, state, NOW+timedelta(minutes=20))[1] == "unchanged"
    assert commit_rotation(state, pool[0], NOW+timedelta(hours=1), "same", pool) == state


@pytest.mark.parametrize("now", (datetime(2026, 11, 1, 1, 50, tzinfo=ZoneInfo("America/New_York"),
                                         fold=0),
                                  datetime(2026, 3, 8, 1, 50, tzinfo=ZoneInfo("America/New_York")),
                                  datetime(2026, 11, 9, 23, 50,
                                           tzinfo=ZoneInfo("America/New_York"))))
def test_slots_cross_dst_and_midnight_in_utc(now):
    pool = eligible_species((record(), record("Corvus brachyrhynchos")), NOW, set())
    state = commit_rotation(RotationState(), pool[0], now, "one", pool)
    later = now.astimezone(UTC)+timedelta(minutes=20)
    assert next_species(pool, state, later)[1] == "ready"


def test_boundary_and_naive_clock():
    pool = eligible_species((record(offset=1440), record(offset=0, identifier=2)), NOW, set())
    assert len(pool) == 1 and pool[0].latest == NOW-timedelta(hours=24)
    assert identity("Picoides pubescens") == identity("Dryobates pubescens")
    assert eligible_species((record("Picoides pubescens"),), NOW, set())[
        0].scientific_name == "Dryobates pubescens"
    with pytest.raises(ValueError):
        eligible_species((), datetime(2026, 11, 9), set())
    with pytest.raises(ValueError):
        next_species((), RotationState(), NOW, minutes=1)


def test_fold_uses_latest_utc_instant_not_wall_time_or_id():
    zone = ZoneInfo("America/New_York")
    early = datetime(2026, 11, 1, 1, 30, tzinfo=zone, fold=0)
    late = datetime(2026, 11, 1, 1, 30, tzinfo=zone, fold=1)
    records = (Detection(99, early, "Sparrow", "Zonotrichia albicollis", .95),
               Detection(1, late, "Sparrow", "Zonotrichia albicollis", .95))
    now = datetime(2026, 11, 1, 8, tzinfo=UTC)
    assert eligible_species(records, now, set())[0].latest == late.astimezone(UTC)
