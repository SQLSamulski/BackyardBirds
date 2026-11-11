"""OG priority and rotation are UTC-based, independent of LAN, hardware and provider calls."""

import io
import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta

import pytest
from PIL import Image

from backyard_birds.illustrations import digest
from backyard_birds.og_refresh import current_frames, refresh_plan
from backyard_birds.terminus import TerminusError
from backyard_birds.terminus_service import tick

NOW = datetime(2026, 11, 10, 5, tzinfo=UTC)


def manifest(directory, *, pages=3, latest=True):
    directory.mkdir(parents=True, exist_ok=True)
    screens = ["backyard", "activity", *(f"activity_{i}" for i in range(2, pages+1)), "field_guide"]
    hashes = {}
    for index, screen in enumerate(screens):
        image = Image.new("1", (800, 480), 1)
        image.putpixel((index, 0), 0)
        stream = io.BytesIO()
        image.save(stream, format="PNG")
        data = stream.getvalue()
        (directory / f"{screen}.png").write_bytes(data)
        hashes[screen] = digest(data)
    status = {"state": "fresh", "artwork": "local", "as_of": NOW.isoformat(),
              "activity_pages": pages, "playlist": screens, "images": hashes,
              "latest_observation": {"id": 7, "timestamp": (NOW-timedelta(minutes=1)).isoformat()}
              if latest else None}
    (directory / "status.json").write_text(json.dumps(status))
    return status


def test_new_event_then_all_idle_activity_pages_and_field_guide(tmp_path):
    status = manifest(tmp_path)
    plan = refresh_plan(status, {}, NOW)
    assert plan["screen"] == "backyard" and plan["reason"] == "new_observation"
    assert plan["effective_hold_seconds"] == 360
    state = plan["next_state"]
    assert refresh_plan(status, state, NOW+timedelta(minutes=2))["screen"] is None
    for index, screen in enumerate(("activity", "activity_2", "activity_3", "field_guide",
                                     "backyard", "activity"), 1):
        plan = refresh_plan(status, state, NOW+timedelta(seconds=360*index))
        assert plan["screen"] == screen
        state = plan["next_state"]


def test_repeat_clip_updates_priority_but_cooldown_does_not_consume_event(tmp_path):
    status = manifest(tmp_path)
    state = refresh_plan(status, {}, NOW)["next_state"]
    status["latest_observation"] = {"id": 8, "timestamp": (NOW+timedelta(seconds=20)).isoformat()}
    deferred = refresh_plan(status, state, NOW+timedelta(seconds=30))
    assert deferred["reason"] == "cooldown" and deferred["next_state"]["observed"]["id"] == 7
    updated = refresh_plan(status, state, NOW+timedelta(seconds=60))
    assert updated["screen"] == "backyard" and updated["next_state"]["observed"]["id"] == 8


@pytest.mark.parametrize("current", ["backyard", "activity", "activity_2", "field_guide"])
def test_new_observation_interrupts_every_view_and_resumes_after_backyard(tmp_path, current):
    status = manifest(tmp_path, pages=2)
    state = refresh_plan(status, {}, NOW)["next_state"]
    state.update(screen=current, idle_cursor=current)
    status["latest_observation"] = {"id": 8, "timestamp": (NOW+timedelta(seconds=1)).isoformat()}
    switched = refresh_plan(status, state, NOW+timedelta(seconds=60))
    assert switched["screen"] == "backyard"
    assert switched["reason"] == "new_observation"
    resumed = refresh_plan(status, switched["next_state"], NOW+timedelta(seconds=420))
    assert resumed["screen"] == "activity"


def test_rewound_event_never_reannounced_and_removed_page_is_not_selected(tmp_path):
    status = manifest(tmp_path, pages=1)
    state = refresh_plan(status, {}, NOW)["next_state"] | {"idle_cursor": "activity_3"}
    status["latest_observation"] = {"id": 1, "timestamp": (NOW-timedelta(hours=2)).isoformat()}
    assert refresh_plan(status, state, NOW+timedelta(hours=1))["screen"] == "backyard"


def test_dst_fold_compares_instants_not_wall_clock(tmp_path):
    status = manifest(tmp_path)
    status["latest_observation"] = {"id": 7, "timestamp": "2026-11-01T01:55:00-04:00"}
    first = datetime.fromisoformat("2026-11-01T01:56:00-04:00")
    state = refresh_plan(status, {}, first)["next_state"]
    status["latest_observation"] = {"id": 8, "timestamp": "2026-11-01T01:10:00-05:00"}
    assert refresh_plan(status, state, first+timedelta(minutes=16))["screen"] == "backyard"


def test_empty_source_and_slow_device_have_explicit_policy(tmp_path):
    status = manifest(tmp_path, latest=False)
    plan = refresh_plan(status, {}, NOW, device_refresh_seconds=900)
    assert plan["screen"] == "backyard"
    assert plan["effective_rotation_seconds"] == 960
    assert refresh_plan(status, plan["next_state"], NOW+timedelta(minutes=5))["screen"] is None


@pytest.mark.parametrize("change", ["stale", "hash", "traversal", "incomplete", "missing_event"])
def test_reject_incomplete_stale_or_tampered_source(tmp_path, change):
    status = manifest(tmp_path)
    if change == "stale":
        status["as_of"] = (NOW-timedelta(hours=1)).isoformat()
    elif change == "hash":
        (tmp_path / "activity_2.png").write_bytes(b"bad")
    elif change == "traversal":
        status["playlist"][1] = "../../secret"
    elif change == "incomplete":
        del status["images"]["activity_3"]
    else:
        del status["latest_observation"]
    (tmp_path / "status.json").write_text(json.dumps(status))
    with pytest.raises((ValueError, OSError)):
        current_frames(tmp_path, NOW)


def test_concurrent_sync_manifest_replacement_is_detected(tmp_path, monkeypatch):
    import backyard_birds.og_refresh as module

    status = manifest(tmp_path)
    prepare = module.prepare

    def changed(*args):
        result = prepare(*args)
        (tmp_path / "status.json").write_text(json.dumps(status | {"state": "stale"}))
        return result

    monkeypatch.setattr(module, "prepare", changed)
    with pytest.raises(ValueError, match="changed"):
        current_frames(tmp_path, NOW)


def service_config():
    return {"enabled": True, "terminus_url": "http://127.0.0.1:2300",
            "image_origin": "http://127.0.0.1:8765", "device_id": 42,
            "max_source_age_seconds": 300, "rotation_seconds": 300,
            "latest_hold_seconds": 300, "poll_seconds": 60, "min_publish_seconds": 60}


def test_dry_run_never_reads_credentials_connects_or_writes_state(tmp_path):
    manifest(tmp_path / "renders")
    state = tmp_path / "state"
    result = tick(service_config(), tmp_path / "renders", state, now=NOW)
    assert result["state"] == "dry_run" and result["screen"] == "backyard"
    assert not state.exists()


def test_failed_handoff_keeps_event_and_rotation_pending(tmp_path):
    from backyard_birds.illustrations import write_json

    manifest(tmp_path / "renders")
    state_dir = tmp_path / "state"

    class FailedClient:
        def device(self, identifier):
            return {"id": 42, "refresh_rate": 300}

        def handoff(self, *args, **kwargs):
            raise TerminusError("simulated failure")

    state_dir.mkdir()
    previous = {"schema": 1, "schedule": {"idle_cursor": "activity_2"}}
    write_json(state_dir / "terminus.json", previous)
    with pytest.raises(TerminusError):
        tick(service_config(), tmp_path / "renders", state_dir, now=NOW,
             client=FailedClient(), execute=True)
    state = json.loads((state_dir / "terminus.json").read_text())
    assert state["schedule"]["idle_cursor"] == "activity_2"
    assert "observed" not in state["schedule"]
    assert state["schedule"]["retry_after"] > NOW.isoformat()
    retry = refresh_plan(json.loads((tmp_path / "renders/status.json").read_text()),
                         deepcopy(state["schedule"]), NOW+timedelta(minutes=1))
    assert retry["reason"] == "cooldown"
