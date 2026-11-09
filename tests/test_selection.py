"""M4 behavior: false discoveries, continuity, evidence, expiry, and native displays."""

import json
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.__main__ import main
from backyard_birds.birdnet import BirdNETError, Detection, Snapshot
from backyard_birds.cache import SnapshotCache
from backyard_birds.live import to_day
from backyard_birds.selection import SelectionPolicy, SelectionStore, confirmation, evaluate
from backyard_birds.sync import render_snapshot, sync

ORIGIN = "http://birdnet.example.invalid:8180"
T0 = datetime(2026, 11, 7, 12, tzinfo=UTC)
ZONE = "America/New_York"
POLICY = SelectionPolicy()
OLD = "Corvus brachyrhynchos"
NEW = "Colaptes auratus"


def event(identifier, instant, species=OLD, confidence=0.95):
    names = {OLD: "American Crow", NEW: "Northern Flicker",
             "Melanerpes carolinus": "Red-bellied Woodpecker"}
    return Detection(identifier, instant, names.get(species, "Fish Crow"), species, confidence)


def history(records=(), as_of=T0):
    return Snapshot(ORIGIN, ORIGIN, as_of, as_of, "20261031", tuple(records))


def window(snapshot):
    return replace(snapshot, detections=tuple(r for r in snapshot.detections
                                              if r.timestamp >= snapshot.as_of-timedelta(hours=24)))


def baseline():
    records = [event(1, T0-timedelta(days=40))]
    return records, evaluate(history(records), None, POLICY, ZONE)


def candidate():
    records, previous = baseline()
    records += [event(10+i, T0+timedelta(minutes=i+1), NEW) for i in range(3)]
    snapshot = history(records, T0+timedelta(minutes=4))
    return snapshot, evaluate(snapshot, previous, POLICY, ZONE)


def approve_state(state, name=NEW):
    state = json.loads(json.dumps(state))
    state["candidates"][name]["approved"] = True
    return state


def test_bootstrap_is_baseline_not_discovery_and_ids_are_stable():
    snapshot, _ = candidate()
    seeded = evaluate(snapshot, None, POLICY, ZONE)
    assert seeded["candidates"] == {}
    assert seeded["decision"]["reason"] != "New in this record"
    again = evaluate(snapshot, seeded, POLICY, ZONE)
    assert again == seeded
    assert set(seeded["known"]) == {OLD, NEW}


@pytest.mark.parametrize("records", [
    [event(10, T0, NEW)],
    [event(10+i, T0+timedelta(minutes=i), NEW, 0.84) for i in range(3)],
    [event(10+i, T0+timedelta(seconds=i*3), NEW) for i in range(3)],
    [event(10+i, T0+timedelta(minutes=i*20), NEW) for i in range(3)],
])
def test_one_off_low_confidence_overlapping_or_scattered_clips_do_not_confirm(records):
    assert confirmation(records, POLICY) is None
    before, state = baseline()
    result = evaluate(history(before+records, T0+timedelta(hours=1)), state, POLICY, ZONE)
    assert not result["candidates"][NEW]["eligible"]
    assert result["decision"]["reason"] != "New in this record"


def test_confirmed_candidate_requires_approval_and_highlight_expires():
    snapshot, state = candidate()
    assert state["candidates"][NEW]["eligible"]
    assert state["decision"]["reason"] != "New in this record"
    approved = approve_state(state)
    selected = evaluate(snapshot, approved, POLICY, ZONE)
    assert selected["decision"]["reason"] == "New in this record"
    assert selected["decision"]["featured"] == NEW
    # Extra confirmations cannot restart the original discovery clock.
    later = replace(snapshot, as_of=T0+timedelta(hours=23), detections=snapshot.detections+(
        event(15, T0+timedelta(hours=22), NEW),))
    refreshed = evaluate(later, selected, POLICY, ZONE)
    assert refreshed["candidates"][NEW]["confirmed_at"] == state["candidates"][NEW]["confirmed_at"]
    before_expiry = evaluate(replace(later, as_of=T0+timedelta(hours=24, minutes=2, seconds=59)),
                             refreshed, POLICY, ZONE)
    assert before_expiry["decision"]["reason"] == "New in this record"
    expired = evaluate(replace(later, as_of=T0+timedelta(hours=24, minutes=3)),
                       before_expiry, POLICY, ZONE)
    assert not expired["candidates"][NEW]["eligible"]
    assert expired["decision"]["reason"] != "New in this record"
    # A cached render crossing the expiry cannot extend a discovery highlight.
    day = to_day(window(snapshot), selection=selected, clock=T0+timedelta(days=1, minutes=3))
    assert day.feature_context != "New in this record"


def test_manual_approval_requires_current_confirmation_and_fresh_history(tmp_path):
    snapshot, state = candidate()
    store = SelectionStore(tmp_path)
    store.save(state)
    with pytest.raises(ValueError):
        store.approve(ORIGIN, OLD, now=snapshot.as_of)
    with pytest.raises(ValueError):
        store.approve(ORIGIN, NEW, now=snapshot.as_of+timedelta(hours=2))
    store.approve(ORIGIN, NEW, now=snapshot.as_of)
    assert store.load(ORIGIN)["candidates"][NEW]["approved"]
    assert store.load("http://other.invalid") is None


def test_duplicate_poll_does_not_count_as_confirmation():
    records, state = baseline()
    records += [event(10, T0+timedelta(minutes=1), NEW)]
    first = evaluate(history(records, T0+timedelta(minutes=2)), state, POLICY, ZONE)
    for minute in range(3, 10):
        first = evaluate(history(records, T0+timedelta(minutes=minute)), first, POLICY, ZONE)
    assert first["candidates"][NEW]["confirmed_at"] is None
    with pytest.raises(ValueError, match="duplicate"):
        evaluate(history(records+[records[-1]], T0+timedelta(minutes=11)), first, POLICY, ZONE)


def test_preexisting_low_confidence_species_is_not_rediscovered():
    records, state = baseline()
    records += [event(2, T0-timedelta(days=2), NEW, 0.2)]
    state = evaluate(history(records), state, POLICY, ZONE)
    records += [event(10+i, T0+timedelta(minutes=i+1), NEW) for i in range(3)]
    result = evaluate(history(records, T0+timedelta(minutes=4)), state, POLICY, ZONE)
    assert NEW not in result["candidates"]


@pytest.mark.parametrize("damage", ["deleted_anchor", "reused_id", "long_gap", "policy"])
def test_reset_deletion_gap_or_policy_change_latches_novelty_off(damage):
    snapshot, state = candidate()
    state = approve_state(state)
    rows = list(snapshot.detections)
    end, policy = snapshot.as_of+timedelta(minutes=1), POLICY
    if damage == "deleted_anchor":
        rows.pop(0)
    elif damage == "reused_id":
        rows[0] = replace(rows[0], timestamp=T0-timedelta(days=1))
    elif damage == "long_gap":
        end += timedelta(days=2)
    else:
        policy = replace(POLICY, confidence=0.9)
    damaged = evaluate(history(rows, end), state, policy, ZONE)
    assert not damaged["continuous"]
    assert damaged["decision"]["reason"] != "New in this record"
    restored = evaluate(history(snapshot.detections, end+timedelta(minutes=1)),
                        damaged, policy, ZONE)
    assert not restored["continuous"]
    reset = evaluate(history(snapshot.detections, end+timedelta(minutes=2)),
                     restored, policy, ZONE, reset_baseline=True)
    assert reset["continuous"] and reset["known"] == state["known"]
    assert reset["candidates"] == {}


def test_backfill_revokes_discovery_and_source_or_clock_mismatch_fails():
    snapshot, state = candidate()
    state = approve_state(state)
    backfilled = replace(snapshot, detections=snapshot.detections+(
        event(5, T0-timedelta(days=1), NEW),), as_of=snapshot.as_of+timedelta(minutes=1))
    result = evaluate(backfilled, state, POLICY, ZONE)
    assert not result["candidates"][NEW]["eligible"]
    assert not result["candidates"][NEW]["approved"]
    with pytest.raises(ValueError):
        evaluate(replace(snapshot, source="http://other.invalid"), state, POLICY, ZONE)
    with pytest.raises(ValueError, match="backwards"):
        early = replace(snapshot, as_of=T0, detections=snapshot.detections[:1])
        evaluate(early, state, POLICY, ZONE)


def rare_history():
    rows = [event(1, T0-timedelta(days=40))]
    rows += [event(10+i, T0-timedelta(days=i+2)) for i in range(20)]
    rows += [event(100, T0-timedelta(days=5), NEW)]
    rows += [event(110+i, T0-timedelta(minutes=i+1), NEW) for i in range(3)]
    rows += [event(120+i, T0-timedelta(minutes=i+1)) for i in range(3)]
    return history(rows)


def test_rarity_uses_local_active_dates_prior_to_window_not_global_status():
    result = evaluate(rare_history(), None, POLICY, ZONE)
    decision = result["decision"]
    assert decision["rarity_assessed"] and decision["active_dates"] == 20
    assert decision["uncommon"] == [NEW]
    assert decision["featured"] == NEW and decision["reason"] == "Uncommon here"
    assert result["candidates"] == {}  # Bootstrap rarity never becomes first-ever.


@pytest.mark.parametrize("confidence,count,separation,expected", [
    (0.75, 2, 60, True), (0.84, 2, 60, True),
    (0.749, 2, 60, False), (0.95, 1, 60, False),
    (0.95, 2, 59, False), (0.95, 2, 1800, True), (0.95, 2, 1801, False),
])
def test_uncommon_has_gentler_evidence_without_weakening_discoveries(
        confidence, count, separation, expected):
    snapshot = rare_history()
    # Reference dates also qualify at 75%; use the same floor in both windows.
    rows = [replace(r, confidence=0.75) for r in snapshot.detections if r.id < 110]
    current = [event(200+i, T0-timedelta(hours=1)+timedelta(seconds=i*separation),
                     NEW, confidence) for i in range(count)]
    result = evaluate(history(rows+current), None, POLICY, ZONE)
    assert result["decision"]["rarity_assessed"]
    assert (NEW in result["decision"]["uncommon"]) == expected
    assert confirmation(current, POLICY) is None  # Still requires 3 at >=85%.


def test_uncommon_tuning_and_legacy_policies_preserve_discovery_baseline(tmp_path):
    snapshot, state = candidate()
    state = approve_state(state)
    baseline_stamp, known = state["baseline"], state["known"]
    # Legacy stored state has neither new field and remains readable.
    state["policy"].pop("uncommon_confidence")
    state["policy"].pop("uncommon_confirmations")
    store = SelectionStore(tmp_path)
    store.save(state)
    for policy in (POLICY, replace(POLICY, uncommon_confidence=0.8, uncommon_confirmations=3)):
        state = evaluate(snapshot, store.load(ORIGIN), policy, ZONE)
        assert state["continuous"] and state["baseline"] == baseline_stamp
        assert state["known"] == known and state["candidates"][NEW]["approved"]
        assert state["decision"]["reason"] == "New in this record"
        store.save(state)


@pytest.mark.parametrize("kind", ["short_history", "few_days", "low_confidence", "no_repeat"])
def test_insufficient_rarity_evidence_does_not_claim_uncommon(kind):
    snapshot = rare_history()
    rows = list(snapshot.detections)
    if kind == "short_history":
        rows = rows[1:]
    if kind == "few_days":
        rows = [r for r in rows if not 10 <= r.id <= 27]
    if kind == "low_confidence":
        rows = [replace(r, confidence=0.3) if r.scientific_name == NEW else r for r in rows]
    if kind == "no_repeat":
        rows = [r for r in rows if r.id not in {111, 112}]
    result = evaluate(replace(snapshot, detections=tuple(rows)), None, POLICY, ZONE)
    assert NEW not in result["decision"]["uncommon"]
    if kind in {"short_history", "few_days"}:
        assert not result["decision"]["rarity_assessed"]


def test_feature_hold_prevents_flapping_but_discovery_overrides():
    rows, before = baseline()
    rows += [event(10+i, T0-timedelta(minutes=i+1)) for i in range(3)]
    state = evaluate(history(rows), before, POLICY, ZONE)
    rows += [event(20+i, T0+timedelta(minutes=i+1), NEW) for i in range(4)]
    latest = history(rows, T0+timedelta(minutes=5))
    pending = evaluate(latest, state, POLICY, ZONE)
    assert pending["decision"]["featured"] == OLD
    approved = approve_state(pending)
    promoted = evaluate(latest, approved, POLICY, ZONE)
    assert promoted["decision"]["featured"] == NEW
    assert promoted["decision"]["reason"] == "New in this record"


@pytest.mark.parametrize("end,times", [
    (datetime(2026, 11, 1, 7, tzinfo=UTC), [datetime(2026, 11, 1, 5, 59, tzinfo=UTC),
                                         datetime(2026, 11, 1, 6, 0, tzinfo=UTC),
                                         datetime(2026, 11, 1, 6, 1, tzinfo=UTC)]),
    (datetime(2026, 3, 8, 8, tzinfo=UTC), [datetime(2026, 3, 8, 6, 59, tzinfo=UTC),
                                        datetime(2026, 3, 8, 7, 0, tzinfo=UTC),
                                        datetime(2026, 3, 8, 7, 1, tzinfo=UTC)]),
])
def test_confirmation_across_dst_transitions_uses_elapsed_utc(end, times):
    records = [event(i, t, NEW) for i, t in enumerate(times, 1)]
    assert confirmation(records, POLICY) == times[-1]
    assert sum(to_day(window(history(records, end))).hourly) == 3


@pytest.mark.parametrize("field,value", [("confidence", -1), ("confidence", float("nan")),
                                       ("uncommon_confidence", -1),
                                       ("uncommon_confidence", 1.01),
                                       ("uncommon_confidence", float("nan")),
                                       ("uncommon_confirmations", 1),
                                       ("uncommon_confirmations", 21),
                                       ("uncommon_confirmations", True),
                                       ("confirmations", 1), ("confirmations", 100),
                                       ("hold_minutes", 0), ("minimum_active_days", 31),
                                       ("separation_seconds", 3600)])
def test_invalid_policy_rejected(field, value):
    with pytest.raises(ValueError):
        replace(POLICY, **{field: value})


@pytest.mark.parametrize("mode", ["rare", "discovery", "stale", "empty"])
def test_selection_native_previews_fit_and_all_qrs_decode(mode, monkeypatch, tmp_path):
    from test_collection import SCREENS, collect_text

    if mode == "rare":
        full = rare_history()
        state = evaluate(full, None, POLICY, ZONE)
    elif mode == "empty":
        full = history()
        state = evaluate(full, None, POLICY, ZONE)
    else:
        full, state = candidate()
        state = evaluate(full, approve_state(state), POLICY, ZONE)
    snapshot = window(full)
    day = to_day(snapshot, selection=state, stale=mode == "stale")
    labels = collect_text(monkeypatch)
    for name, render in SCREENS.items():
        image = render(day)
        assert image.mode == "1" and image.size == (800, 480)
        from backyard_birds.field_guide import featured_entry
        entry = featured_entry(day)
        expected = (day.activity_qr if name == "activity" else
                    entry.qr_target if name == "field_guide" and entry else day.qr_target)
        assert zxingcpp.read_barcode(image.convert("L")).text == expected
    assert all("…" not in line for lines in labels.values() for line in lines)
    assert "first-ever" not in " ".join(labels)
    if mode == "stale":
        assert "New in this record" not in labels
        assert any(label.startswith("Last available") for label in labels)
        assert not day.rarity_assessed and not day.rare
    render_snapshot(snapshot, tmp_path, selection=state, stale=mode == "stale")
    for path in tmp_path.glob("*.png"):
        with Image.open(path) as image:
            assert image.mode == "1" and image.size == (800, 480)


def test_approval_and_status_cli_are_offline(tmp_path, monkeypatch, capsys):
    snapshot, state = candidate()
    store = SelectionStore(tmp_path)
    store.save(state)
    monkeypatch.setattr("backyard_birds.selection.datetime", type("Clock", (), {
        "now": staticmethod(lambda _: snapshot.as_of)}))
    monkeypatch.setattr(sys, "argv", ["birds", "selection-status", "--base-url", ORIGIN,
                                    "--data-dir", str(tmp_path)])
    main()
    assert NEW in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["birds", "approve-discovery", NEW, "--base-url", ORIGIN,
                                    "--data-dir", str(tmp_path)])
    main()
    assert store.load(ORIGIN)["candidates"][NEW]["approved"]


def test_history_failure_keeps_new_window_data_without_novelty(tmp_path, monkeypatch):
    from backyard_birds.birdnet import BirdNETClient

    full = rare_history()
    client = BirdNETClient(ORIGIN)
    monkeypatch.setattr(client, "fetch_history", lambda: (_ for _ in ()).throw(BirdNETError("cap")))
    monkeypatch.setattr(client, "fetch", lambda: window(full))
    monkeypatch.setattr("backyard_birds.sync.is_stale", lambda _: False)
    assert sync(client, SnapshotCache(tmp_path / "data"), tmp_path / "out", policy=POLICY)
    status = json.loads((tmp_path / "out/status.json").read_text())
    assert status["selection"] == "unavailable" and not status["rarity_assessed"]
    assert not SelectionStore(tmp_path / "data").path.exists()


def test_successful_sync_and_offline_cache_render_use_same_selection(tmp_path, monkeypatch):
    from backyard_birds.birdnet import BirdNETClient

    full = rare_history()
    client = BirdNETClient(ORIGIN)
    monkeypatch.setattr(client, "fetch_history", lambda: full)
    monkeypatch.setattr("backyard_birds.sync.is_stale", lambda _: False)
    monkeypatch.setattr("backyard_birds.__main__.is_stale", lambda _: False)
    cache = SnapshotCache(tmp_path / "data")
    assert sync(client, cache, tmp_path / "out", policy=POLICY)
    state = SelectionStore(tmp_path / "data").load(ORIGIN)
    assert state["decision"]["reason"] == "Uncommon here"
    monkeypatch.setattr(sys, "argv", ["birds", "render", "--base-url", ORIGIN,
                                    "--data-dir", str(tmp_path / "data"),
                                    "--output", str(tmp_path / "cached.png")])
    main()
    assert (tmp_path / "cached.png").read_bytes() == (tmp_path / "out/backyard.png").read_bytes()


def test_full_history_adapter_enumerates_without_calendar_filters():
    from test_birdnet import api, row

    client, requests = api([row(1, "2026-08-03T08:00:00-04:00"), row(2)])
    assert len(client.fetch_history().detections) == 2
    assert "start_date" not in requests[1].url.params
    assert requests[1].url.params["sortBy"] == "date_asc"
    assert len(client.fetch().detections) == 1


def test_retracted_confirmations_and_disappearing_species_cannot_celebrate_again():
    snapshot, state = candidate()
    selected = evaluate(snapshot, approve_state(state), POLICY, ZONE)
    removed = replace(snapshot, detections=snapshot.detections[:2],
                      as_of=snapshot.as_of+timedelta(minutes=1))
    retracted = evaluate(removed, selected, POLICY, ZONE)
    assert not retracted["candidates"][NEW]["eligible"]
    assert retracted["decision"]["reason"] != "New in this record"
    assert retracted["known"][NEW] == state["known"][NEW]


def test_stale_history_does_not_create_or_mutate_selection(tmp_path, monkeypatch):
    from backyard_birds.birdnet import BirdNETClient

    snapshot, state = candidate()
    store = SelectionStore(tmp_path / "data")
    store.save(state)
    before = store.path.read_bytes()
    client = BirdNETClient(ORIGIN)
    monkeypatch.setattr(client, "fetch_history", lambda: snapshot)
    monkeypatch.setattr("backyard_birds.sync.is_stale", lambda _: True)
    assert not sync(client, SnapshotCache(tmp_path / "data"), tmp_path / "out", policy=POLICY)
    assert store.path.read_bytes() == before
    assert json.loads((tmp_path / "out/status.json").read_text())["state"] == "stale"


def test_offline_sync_displays_cached_feature_without_new_discovery(tmp_path, monkeypatch):
    from backyard_birds.birdnet import BirdNETClient

    snapshot, state = candidate()
    selected = evaluate(snapshot, approve_state(state), POLICY, ZONE)
    store = SelectionStore(tmp_path / "data")
    store.save(selected)
    cache = SnapshotCache(tmp_path / "data")
    cache.save(window(snapshot))
    client = BirdNETClient(ORIGIN)

    def offline():
        raise BirdNETError("offline")
    monkeypatch.setattr(client, "fetch", offline)
    monkeypatch.setattr(client, "fetch_history", offline)
    assert not sync(client, cache, tmp_path / "out", policy=POLICY)
    status = json.loads((tmp_path / "out/status.json").read_text())
    assert status["state"] == "stale" and status["selection"] == "cached"
    assert store.load(ORIGIN) == selected


def test_regressed_stale_source_cannot_replace_newer_cached_snapshot(tmp_path, monkeypatch):
    from backyard_birds.birdnet import BirdNETClient

    snapshot = window(rare_history())
    cache = SnapshotCache(tmp_path / "data")
    cache.save(snapshot)
    client = BirdNETClient(ORIGIN)
    older = history((), T0-timedelta(days=1))
    monkeypatch.setattr(client, "fetch_history", lambda: older)
    monkeypatch.setattr("backyard_birds.sync.is_stale", lambda _: True)
    assert not sync(client, cache, tmp_path / "out", policy=POLICY)
    assert cache.load(ORIGIN) == snapshot
    assert json.loads((tmp_path / "out/status.json").read_text())["as_of"] == T0.isoformat()


def test_corrupt_selection_state_fails_cleanly_before_overwriting_output(tmp_path, monkeypatch):
    snapshot, state = candidate()
    cache = SnapshotCache(tmp_path / "data")
    cache.save(window(snapshot))
    state["known"] = []
    SelectionStore(tmp_path / "data").save(state)
    output = tmp_path / "previous.png"
    output.write_bytes(b"last-known-good")
    monkeypatch.setattr(sys, "argv", ["birds", "render", "--base-url", ORIGIN,
                                    "--data-dir", str(tmp_path / "data"),
                                    "--output", str(output)])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
    assert output.read_bytes() == b"last-known-good"


def test_confirmation_accepts_exact_threshold_and_time_window_boundary():
    rows = [event(1, T0, NEW, 0.85), event(2, T0+timedelta(minutes=1), NEW, 0.85),
            event(3, T0+timedelta(minutes=30), NEW, 0.85)]
    assert confirmation(rows, POLICY) == rows[-1].timestamp
    rows[-1] = replace(rows[-1], timestamp=rows[-1].timestamp+timedelta(microseconds=1))
    assert confirmation(rows, POLICY) is None


def test_latest_detection_overrides_the_feature_suggestion_without_changing_totals():
    full = rare_history()
    state = evaluate(full, None, POLICY, ZONE)
    assert state["decision"]["featured"] == NEW
    day = to_day(window(full), selection=state)
    assert day.featured.scientific_name == OLD
    assert day.qr_target == "https://www.allaboutbirds.org/guide/American_Crow/sounds"
    assert day.feature_context == "Latest bird heard"
    assert sum(day.hourly) == 6
    assert NEW in {b.scientific_name for b in day.rare}


def test_latest_detection_uses_timestamp_then_event_id_not_species_frequency():
    from test_birdnet import api, row

    client, _ = api([row(1, commonName="American Crow", scientificName=OLD),
                     row(2),
                     row(3, "2026-11-07T13:00:00-05:00", commonName="American Crow",
                         scientificName=OLD)])
    day = to_day(client.fetch())
    assert day.featured.scientific_name == NEW
    assert day.qr_target == "https://www.allaboutbirds.org/guide/Northern_Flicker/sounds"
    assert day.recent[0].scientific_name == NEW
