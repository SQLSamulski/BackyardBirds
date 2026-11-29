"""Solar scheduling contracts, offline and independent of the owner's device."""

import json
from datetime import UTC, date, datetime
from types import SimpleNamespace

import httpx
import pytest

import backyard_birds.refresh_schedule as module
from backyard_birds.refresh_schedule import (
    apply_schedule,
    sun_day,
    validate_schedule,
    wake_plan,
)


def settings():
    return validate_schedule({"enabled": True})


def days(first="2026-11-29", second="2026-11-30", rise=420, sunset=1020):
    return {d: {"date": d, "available": True, "sunrise": rise, "sunset": sunset}
            for d in (first, second)}


@pytest.mark.parametrize(("hour", "minute", "phase", "seconds"), [
    (6, 15, "chorus", 90), (8, 59, "chorus", 60),
    (9, 0, "day", 300), (17, 0, "night", 3600), (5, 50, "night", 1410),
])
def test_phase_boundaries_and_pre_dawn_bridge(hour, minute, phase, seconds):
    now = datetime(2026, 11, 29, hour + 5, minute, tzinfo=UTC)
    plan = wake_plan(settings(), now, days(), 60)
    assert (plan["phase"], plan["seconds"]) == (phase, seconds)


def test_dst_night_and_midnight_use_elapsed_time():
    plan = wake_plan(settings(), datetime(2026, 11, 1, 5, 30, tzinfo=UTC),
                     days("2026-11-01", "2026-11-02"), 60)
    assert plan["seconds"] == 3600
    assert plan["chorus_start"] == "2026-11-01T06:15:00-05:00"
    plan = wake_plan(settings(), datetime(2026, 11, 30, 4, 45, tzinfo=UTC), days(), 60)
    assert plan["phase"] == "night" and plan["seconds"] == 3600


@pytest.mark.parametrize("change", [{"night_seconds": 0}, {"chorus_seconds": True},
                                     {"start_offset_minutes": 200}, {"oops": 1}])
def test_invalid_settings_fail(change):
    with pytest.raises(ValueError):
        validate_schedule({"enabled": True, **change})


def test_missing_or_wrong_date_sun_is_rejected():
    for value in ({"available": False}, {}, days()["2026-11-30"]):
        with pytest.raises(ValueError):
            sun_day(value, date(2026, 11, 29))


def test_owned_device_change_disable_and_manual_override(tmp_path, monkeypatch):
    device = {"id": 1, "playlist_id": 2, "refresh_rate": 90}
    calls = []

    def request(method, path, payload):
        calls.append(payload)
        device.update(payload["device"])

    client = SimpleNamespace(origin="http://127.0.0.1:2300", device=lambda _: dict(device),
                             request=request)
    state = {"schema": 1, "resources": {"bound": True, "device_id": 1, "playlist_id": 2,
                                       "server": client.origin}}
    config = {"refresh_schedule": settings(), "birdnet_url": "http://127.0.0.1:8180",
              "poll_seconds": 60}
    monkeypatch.setattr(module, "solar_days", lambda *a: days())
    now = datetime(2026, 11, 29, 23, tzinfo=UTC)
    assert apply_schedule(config, state, tmp_path, client, now)["seconds"] == 3600
    assert state["resources"]["previous_refresh_rate"] == 90
    assert calls == [{"device": {"refresh_rate": 3600}}]
    apply_schedule(config, state, tmp_path, client, now)
    assert len(calls) == 1  # No repeated PATCH at a stable rate.
    device["refresh_rate"] = 600
    assert apply_schedule(config, state, tmp_path, client, now)["state"] == "manual_override"
    assert len(calls) == 1
    device["refresh_rate"] = 3600
    config["refresh_schedule"]["enabled"] = False
    assert apply_schedule(config, state, tmp_path, client, now)["state"] == "restored"
    assert device["refresh_rate"] == 90
    assert "previous_refresh_rate" not in state["resources"]


def test_sun_outage_falls_back_and_unbound_never_mutates(tmp_path, monkeypatch):
    def unavailable(*args):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(module, "solar_days", unavailable)
    config = {"refresh_schedule": settings(), "birdnet_url": "http://127.0.0.1:8180",
              "poll_seconds": 60}
    client = SimpleNamespace(origin="http://127.0.0.1:2300")
    now = datetime(2026, 11, 29, 23, tzinfo=UTC)
    result = apply_schedule(config, {}, tmp_path, client, now)
    assert result["state"] == "waiting_for_device_binding"
    device = {"id": 1, "playlist_id": 2, "refresh_rate": 300}
    client.device = lambda _: device
    state = {"resources": {"bound": True, "device_id": 1, "playlist_id": 2,
                           "server": client.origin}}
    assert apply_schedule(config, state, tmp_path, client, now)["phase"] == "fallback"
    device["playlist_id"] = 99
    with pytest.raises(ValueError, match="ownership"):
        apply_schedule(config, state, tmp_path, client, now)


def test_solar_cache_only_uses_correct_source_and_dates(tmp_path, monkeypatch):
    real_client = httpx.Client
    requests = []

    def handler(request):
        key = request.url.params["date"]
        requests.append(key)
        return httpx.Response(200, json=days()[key])

    monkeypatch.setattr(module.httpx, "Client", lambda **kw: real_client(
        transport=httpx.MockTransport(handler), **kw))
    now = datetime(2026, 11, 29, 12, tzinfo=UTC)
    from zoneinfo import ZoneInfo

    for _ in range(2):
        assert module.solar_days("http://127.0.0.1", tmp_path, now,
                                 ZoneInfo("America/New_York")) == days()
    assert len(requests) == 2
    module.solar_days("http://127.0.0.2", tmp_path, now, ZoneInfo("America/New_York"))
    assert len(requests) == 4


@pytest.mark.parametrize("external_rate", [False, True])
def test_disconnect_restores_only_app_managed_rate(tmp_path, external_rate):
    from test_terminus import ORIGIN, FakeTerminus, png

    from backyard_birds.terminus import TerminusClient

    server = FakeTerminus()
    def handler(request):
        if request.method == "PATCH" and request.url.path == "/api/devices/42":
            changes = json.loads(request.content)["device"]
            assert set(changes) <= {"playlist_id", "refresh_rate"}
            server.device.update(changes)
            return httpx.Response(200, json={"data": server.device})
        return server.handler(request)

    credentials = tmp_path / "credentials.json"
    credentials.write_text(json.dumps({"access_token": "FAKE-JWT-SECRET"}))
    transport = httpx.Client(transport=httpx.MockTransport(handler))
    client = TerminusClient(ORIGIN, credentials, client=transport)
    resources = {}
    data = png()
    client.handoff(data, server.frame(data), resources, lambda: None)
    resources.update(previous_refresh_rate=300, managed_refresh_rate=3600)
    server.device["refresh_rate"] = 600 if external_rate else 3600
    client.restore(resources)
    assert server.device["refresh_rate"] == (600 if external_rate else 300)
    assert server.device["playlist_id"] == 9
    client.restore(resources)
    transport.close()
