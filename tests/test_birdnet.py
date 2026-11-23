"""Synthetic v20261031 contracts; tests never need the home LAN."""

import json
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import zxingcpp
from PIL import Image

from backyard_birds.__main__ import main
from backyard_birds.activity import hour_labels
from backyard_birds.birdnet import BirdNETClient, BirdNETError, normalize, utc_instant
from backyard_birds.cache import SnapshotCache
from backyard_birds.live import to_day
from backyard_birds.sync import is_stale, render_snapshot, sync

ORIGIN = "http://birdnet.example.invalid:8180"
AS_OF = "2026-11-07T15:00:00-05:00"


def row(identifier=1, timestamp="2026-11-07T14:30:00-05:00", **changes):
    return {"id": identifier, "timestamp": timestamp,
            "commonName": "Northern Flicker", "scientificName": "Colaptes auratus",
            "confidence": 0.91, "verified": "unverified",
            "clipName": "PRIVATE-RECORDING-DO-NOT-RETAIN.wav", **changes}


def api(rows=None, *, as_of=AS_OF, page_size=2, transform=None):
    records = [row()] if rows is None else rows
    requests = []

    def handler(request):
        assert request.method == "GET"
        if request.url.path == "/api/v2/species":
            return httpx.Response(404)  # Optional metadata absent on this synthetic source.
        requests.append(request)
        if request.url.path == "/api/v2/health":
            payload = {"version": "20261031", "database_status": "connected", "timestamp": as_of}
        else:
            assert request.url.path == "/api/v2/detections"
            offset = int(request.url.params["offset"])
            payload = {"data": records[offset:offset + page_size], "total": len(records),
                       "limit": page_size, "offset": offset}
        if transform:
            payload = transform(request, payload)
        return httpx.Response(200, json=payload)

    client = BirdNETClient(ORIGIN, page_size=page_size,
                          client=httpx.Client(transport=httpx.MockTransport(handler)))
    return client, requests


def test_pagination_exact_window_false_positives_and_whitelist():
    client, requests = api([
        row(1, "2026-11-06T14:59:59-05:00"),  # outside
        row(2, "2026-11-06T15:00:00-05:00"),  # inclusive start
        row(3, confidence=0.41),  # no invented confidence threshold
        row(4, verified="false_positive"),
        row(5, "2026-11-07T15:00:00-05:00"),  # exclusive end
    ])
    snapshot = client.fetch()
    assert [r.id for r in snapshot.detections] == [2, 3]
    assert "clipName" not in repr(snapshot)
    assert len(requests) == 4
    assert requests[1].url.params["start_date"] == "2026-11-06"
    assert requests[1].url.params["end_date"] == "2026-11-07"
    assert [int(r.url.params["offset"]) for r in requests[1:]] == [0, 2, 4]
    day = to_day(snapshot)
    assert sum(day.hourly) == sum(sum(r.hourly) for r in day.activity_species) == 2
    assert day.species == 1 and not day.sample_data and not day.rare
    assert day.qr_target == ORIGIN + "/ui/detections/3"
    assert day.recent[0].detail == "Nov 7, 2:30 PM EST"


@pytest.mark.parametrize("change", [
    {"id": True}, {"id": -1}, {"confidence": float("nan")}, {"confidence": 2},
    {"timestamp": "2026-11-01T01:30:00"}, {"timestamp": None},
    {"commonName": ""}, {"scientificName": 6}, {"verified": "unknown"},
])
def test_bad_records_fail_closed(change):
    with pytest.raises(BirdNETError):
        normalize(row(**change))


@pytest.mark.parametrize("mutation", [
    lambda p: p.update(version="future"),
    lambda p: p.update(version="20261030"),
    lambda p: p.update(version="20261131"),
    lambda p: p.update(version=20261122),
    lambda p: p.update(version=None),
    lambda p: p.update(database_status="disconnected"),
    lambda p: p.update(timestamp="2026-11-07T15:00:00"),
])
def test_health_contract(mutation):
    def transform(request, payload):
        if request.url.path.endswith("health"):
            mutation(payload)
        return payload
    client, _ = api(transform=transform)
    with pytest.raises(BirdNETError):
        client.fetch()


@pytest.mark.parametrize("version", ["20261031", "20261122", "20270101"])
@pytest.mark.parametrize("empty", [False, True])
def test_date_releases_validate_and_round_trip_cache(tmp_path, version, empty):
    def transform(request, payload):
        if request.url.path.endswith("health"):
            payload["version"] = version
        return payload
    client, _ = api([] if empty else [row()], transform=transform)
    snapshot = client.fetch()
    assert snapshot.version == version
    assert len(snapshot.detections) == (0 if empty else 1)
    cache = SnapshotCache(tmp_path)
    cache.save(snapshot)
    assert cache.load(ORIGIN) == snapshot


def test_new_release_does_not_bypass_detection_contract():
    def transform(request, payload):
        if request.url.path.endswith("health"):
            payload["version"] = "20261122"
        elif request.url.path.endswith("detections"):
            payload["data"][0]["timestamp"] = "2026-11-07T14:30:00"
        return payload
    client, _ = api(transform=transform)
    with pytest.raises(BirdNETError, match="Invalid BirdNET detection contract"):
        client.fetch()


@pytest.mark.parametrize("kind", ["total", "short", "duplicate", "offset", "limit", "cap"])
def test_incomplete_pages_never_produce_a_snapshot(kind):
    def transform(request, payload):
        if request.url.path.endswith("detections"):
            if kind == "total" and request.url.params["offset"] == "2":
                payload["total"] += 1
            if kind == "short":
                payload["data"] = []
            if kind == "offset":
                payload["offset"] = 999
            if kind == "limit":
                payload["limit"] = 999
        return payload
    client, _ = api([row(1), row(2), row(1 if kind == "duplicate" else 3)], transform=transform)
    if kind == "cap":
        client.max_pages = 1
    with pytest.raises(BirdNETError):
        client.fetch()


@pytest.mark.parametrize("status", [429, 500, 503])
def test_bounded_get_retries(status, monkeypatch):
    monkeypatch.setattr("backyard_birds.birdnet.time.sleep", lambda _: None)
    calls = []

    def handler(request):
        assert request.method == "GET"
        calls.append(request)
        return httpx.Response(status)
    client = BirdNETClient(ORIGIN, client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(BirdNETError):
        client.fetch()
    assert len(calls) == 3


@pytest.mark.parametrize("response", [
    httpx.Response(302, headers={"location": "http://other.invalid"}),
    httpx.Response(401), httpx.Response(200, text="not JSON"),
    httpx.Response(200, content=b"{" , headers={"content-type": "application/json"}),
    httpx.Response(200, content=b" " * (4 * 1024 * 1024 + 1),
                   headers={"content-type": "application/json"}),
])
def test_redirects_auth_and_invalid_payloads_fail(response):
    calls = []

    def handler(request):
        calls.append(request)
        return response
    client = BirdNETClient(ORIGIN, client=httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(BirdNETError):
        client.fetch()
    assert len(calls) == 1


@pytest.mark.parametrize("origin", ["file:///private", "http://user:secret@host", 
                                     "http://host/?token=secret", "http://host/api",
                                     "http://host:99999", "http://host:bad"])
def test_unsafe_configuration_rejected(origin):
    with pytest.raises(BirdNETError):
        BirdNETClient(origin)


def test_cache_transaction_source_isolation_and_replacement(tmp_path):
    snapshot = api([row(1), row(2)])[0].fetch()
    cache = SnapshotCache(tmp_path)
    assert cache.load(ORIGIN) is None and not cache.path.exists()
    cache.save(snapshot)
    assert cache.load(ORIGIN) == snapshot
    assert cache.load("http://different.invalid") is None
    cache.save(replace(snapshot, detections=()))
    assert cache.load(ORIGIN).detections == ()
    assert b"PRIVATE-RECORDING" not in cache.path.read_bytes()


@pytest.mark.parametrize("end, timestamps, duplicate_hour", [
    ("2026-11-01T18:00:00Z", ["2026-11-01T01:30:00-04:00",
                              "2026-11-01T01:30:00-05:00"], True),
    ("2026-03-08T17:00:00Z", ["2026-03-08T01:30:00-05:00",
                              "2026-03-08T03:30:00-04:00"], False),
])
def test_utc_bins_preserve_dst_folds_and_gaps(end, timestamps, duplicate_hour):
    snapshot = api([row(i, t) for i, t in enumerate(timestamps, 1)], as_of=end)[0].fetch()
    day = to_day(snapshot)
    assert len(set(day.bin_starts)) == 24
    assert sum(day.hourly) == 2 and max(day.hourly) == 1
    labels = hour_labels(day)
    assert labels.count("1:00 AM") == (2 if duplicate_hour else 1)
    if not duplicate_hour:
        assert "2:00 AM" not in labels


def test_minute_anchor_and_midnight_are_exact():
    day = to_day(api([row(1, "2026-11-06T23:59:59-05:00"),
                      row(2, "2026-11-07T00:00:00-05:00")],
                     as_of="2026-11-07T10:37:42-05:00")[0].fetch())
    assert sum(day.hourly) == 2
    assert day.bin_starts[0] == utc_instant("2026-11-06T10:37:42-05:00")
    assert hour_labels(day)[0] == "10:37 AM"


@pytest.mark.parametrize("empty", [True, False])
def test_all_cached_outputs_and_contextual_qrs(tmp_path, empty):
    snapshot = api([] if empty else [row()])[0].fetch()
    render_snapshot(snapshot, tmp_path)
    expected = {"backyard": ORIGIN + ("/ui/dashboard" if empty else "/ui/detections/1"),
                "field_guide": ORIGIN + ("/ui/dashboard" if empty else "/ui/detections/1"),
                "activity": ORIGIN + "/ui/dashboard"}
    for name, target in expected.items():
        with Image.open(tmp_path / f"{name}.png") as image:
            assert image.size == (800, 480) and image.mode == "1" and image.format == "PNG"
            assert zxingcpp.read_barcode(image.convert("L")).text == target


def test_failure_uses_same_source_stale_cache_and_no_cache_preserves_files(tmp_path):
    snapshot = api()[0].fetch()
    cache = SnapshotCache(tmp_path / "data")
    cache.save(snapshot)

    def handler(request):
        raise httpx.ConnectError("offline")
    client = BirdNETClient(ORIGIN, retries=0,
                          client=httpx.Client(transport=httpx.MockTransport(handler)))
    output = tmp_path / "output"
    assert sync(client, cache, output) is False
    status = json.loads((output / "status.json").read_text())
    assert status["state"] == "stale" and status["as_of"] == snapshot.as_of.isoformat()
    before = (output / "backyard.png").read_bytes()
    client.source = "http://other.invalid"
    with pytest.raises(BirdNETError, match="existing images kept"):
        sync(client, cache, output)
    assert (output / "backyard.png").read_bytes() == before


def test_render_failure_does_not_replace_any_plate(tmp_path, monkeypatch):
    from backyard_birds import sync as module

    snapshot = api()[0].fetch()
    render_snapshot(snapshot, tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    original = module.save_png

    def fail(day, output, screen, **kwargs):
        if screen == "field_guide":
            raise ValueError("invalid artwork")
        original(day, output, screen, **kwargs)
    monkeypatch.setattr(module, "save_png", fail)
    with pytest.raises(ValueError):
        render_snapshot(snapshot, tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_cached_cli_is_offline_and_age_marks_stale(tmp_path, monkeypatch):
    snapshot = api()[0].fetch()
    cache = SnapshotCache(tmp_path / "data")
    cache.save(snapshot)
    monkeypatch.setattr(BirdNETClient, "fetch", lambda _: pytest.fail("offline means no API"))
    monkeypatch.setattr(sys, "argv", ["birds", "render", "--data-dir", str(tmp_path / "data"),
                                    "--base-url", ORIGIN, "--output", str(tmp_path / "out.png")])
    main()
    assert (tmp_path / "out.png").exists()
    assert not is_stale(snapshot, now=snapshot.as_of + timedelta(minutes=30))
    assert is_stale(snapshot, now=snapshot.as_of + timedelta(hours=2))
    assert is_stale(snapshot, now=snapshot.as_of - timedelta(minutes=6))


def test_missing_cache_cli_exits_cleanly(tmp_path, monkeypatch):
    output = tmp_path / "existing.png"
    output.write_bytes(b"last-known-good")
    monkeypatch.setattr(sys, "argv", ["birds", "render", "--data-dir", str(tmp_path),
                                    "--base-url", ORIGIN, "--output", str(output)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert output.read_bytes() == b"last-known-good"


def test_live_labels_do_not_claim_history_or_rare_species(monkeypatch):
    import backyard_birds.activity as activity
    import backyard_birds.components as components
    import backyard_birds.field_guide as guide
    import backyard_birds.renderer as renderer

    labels = []
    original = components.text_box

    def capture(draw, text, *args, **kwargs):
        labels.append(text)
        return original(draw, text, *args, **kwargs)
    for module in (activity, components, guide, renderer):
        monkeypatch.setattr(module, "text_box", capture)
    day = to_day(api()[0].fetch(), stale=True)
    for render in (activity.render_activity, guide.render_field_guide, renderer.render_backyard):
        render(day)
    assert any(label.startswith("Last available") for label in labels)
    assert any("Past 24 hours" in label for label in labels) and "rare" in labels
    assert not any("SAMPLE" in label or "sample" in label or "history" in label
                   or label.startswith("Since ") for label in labels)


def test_utc_parser_accepts_only_offset_aware_instants():
    assert utc_instant("2026-11-07T15:00:00-05:00") == datetime(2026, 11, 7, 20, tzinfo=UTC)


def test_live_text_including_reviewed_fact_fits_native_regions(monkeypatch):
    from test_collection import SCREENS, collect_text

    client, _ = api([
        row(1, commonName="Fish Crow", scientificName="Corvus ossifragus"),
        row(2, commonName="Fish Crow", scientificName="Corvus ossifragus"),
        row(3, commonName="Red-bellied Woodpecker", scientificName="Melanerpes carolinus"),
    ])
    day = to_day(client.fetch())
    labels = collect_text(monkeypatch)
    for render in SCREENS.values():
        render(day)
    assert day.featured.common_name == "Red-bellied Woodpecker"
    assert "tongue" in day.fact
    assert all("…" not in line for result in labels.values() for line in result)


def test_transient_retry_recovers_and_fresh_sync_saves_cache(tmp_path, monkeypatch):
    monkeypatch.setattr("backyard_birds.birdnet.time.sleep", lambda _: None)
    client, _ = api()
    transport = client.client._transport
    attempts = []

    def handler(request):
        if request.url.path != "/api/v2/species":
            attempts.append(request)
        if len(attempts) == 1:
            return httpx.Response(503)
        return transport.handle_request(request)
    client.client = httpx.Client(transport=httpx.MockTransport(handler))
    snapshot = client.fetch()
    # Deterministic source clock: this is testing successful sync, not wall-clock age.
    monkeypatch.setattr("backyard_birds.sync.is_stale", lambda _: False)
    monkeypatch.setattr(client, "fetch", lambda: snapshot)
    cache = SnapshotCache(tmp_path / "data")
    assert sync(client, cache, tmp_path / "out")
    assert cache.load(ORIGIN) == snapshot and len(attempts) == 3
