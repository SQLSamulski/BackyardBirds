import io
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from backyard_birds.art_library import (
    _lock,
    _save,
    enable_generated_engravings,
    plan_library,
    pose_for,
    recover_completed,
    run_library,
)
from backyard_birds.illustration_jobs import SpendLedger
from backyard_birds.illustrations import IllustrationCatalog, write_json
from backyard_birds.premium_trial import MODEL


def candidate(catalog, name, *, model=MODEL, version="test-full-body", budget_id="test"):
    image = Image.new("RGB", (1024, 1024), "white")
    ImageDraw.Draw(image).ellipse((200, 200, 800, 800), fill="black")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return catalog.add_candidate(name, buffer.getvalue(), generation={
        "model": model, "prompt_version": version, "input_mode": "text", "prompt": "test",
        "reported_usd": .05, "budget_id": budget_id})


def test_empty_plan_and_non_bird_labels_never_generate(tmp_path):
    catalog = IllustrationCatalog(tmp_path / "art")
    plan = plan_library([{"scientific_name": "Siren", "common_name": "Siren"},
                         {"scientific_name": "Pterophylla camellifolia", "common_name": "Katydid"}],
                        catalog, catalog)
    assert plan["jobs"] == [] and len(plan["excluded"]) == 2
    assert pose_for("Chaetura pelagica") == "clinging-trunk"
    assert pose_for("Meleagris gallopavo") == "standing-ground-bird"
    assert pose_for("Branta canadensis") == "standing-waterbird"


def test_dry_run_and_ambiguous_submissions_cannot_be_retried(tmp_path, monkeypatch):
    catalog = IllustrationCatalog(tmp_path / "art")
    plan = plan_library([{"scientific_name": "Corvus brachyrhynchos",
                          "common_name": "American Crow"}], catalog, catalog)
    assert len(plan["jobs"]) == 2
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    result = run_library(path, catalog, catalog, Path("unused"), total_usd="30", key="unused")
    assert all(job["state"] == "pending" for job in result["jobs"])
    plan["jobs"][0]["state"] = "submitted"
    plan["jobs"][1]["state"] = "failed"
    path.write_text(json.dumps(plan))
    monkeypatch.setattr("backyard_birds.art_library._generate", lambda *a: pytest.fail())
    result = run_library(path, catalog, catalog, Path("unused"), total_usd="30",
                         key="unused", execute=True)
    assert not result["complete"]


def test_authorized_thirty_dollar_ceiling_does_not_silently_increase(tmp_path):
    ledger = SpendLedger(tmp_path / "ledger.sqlite3")
    ledger.reserve("first", total_usd="30", attempt_usd=".25", max_attempts=1)
    with pytest.raises(ValueError, match="up to"):
        ledger.reserve("too-high", total_usd="30.01", attempt_usd=".25", max_attempts=1)
    with pytest.raises(ValueError, match="silently"):
        ledger.reserve("changed", total_usd="20", attempt_usd=".25", max_attempts=1)


def test_successful_prewarm_remains_unreviewed_until_explicit_display_enable(tmp_path, monkeypatch):
    engraving = IllustrationCatalog(tmp_path / "engraving")
    color = IllustrationCatalog(tmp_path / "color")
    plan = plan_library([{"scientific_name": "Corvus brachyrhynchos",
                          "common_name": "American Crow"}], engraving, color)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    ledger = tmp_path / "ledger.sqlite3"
    SpendLedger(ledger).reserve("seed", total_usd="30", attempt_usd=".25", max_attempts=1)

    def generate(job, catalog, *args):
        return candidate(catalog, job["scientific_name"], budget_id=job["budget_id"],
                         version="audubon-botanical-watercolor-v2" if job["kind"] == "color"
                         else "test-full-body")

    monkeypatch.setattr("backyard_birds.art_library._generate", generate)
    result = run_library(path, engraving, color, ledger, total_usd="30", key="test", execute=True)
    assert result["complete"]
    assert not list(tmp_path.rglob("approved.json"))
    assert not list(tmp_path.rglob("generated.json"))
    assert enable_generated_engravings(result, engraving) == 1
    assert (engraving.directory("Corvus brachyrhynchos") / "generated.json").exists()
    assert not list((tmp_path / "color").rglob("generated.json"))
    assert not list(tmp_path.rglob("approved.json"))
    assert not path.with_suffix(".lock").exists()


def test_journal_recovery_never_repeats_a_saved_paid_result(tmp_path):
    catalog = IllustrationCatalog(tmp_path / "art")
    job = {"scientific_name": "Corvus brachyrhynchos", "budget_id": "saved-request",
           "kind": "engraving", "state": "submitted", "candidate": None}
    identifier = candidate(catalog, job["scientific_name"], budget_id=job["budget_id"])
    report = {"jobs": [job]}
    recover_completed(report, {"engraving": catalog})
    assert job["state"] == "generated" and job["candidate"] == identifier
    assert job["reported_usd"] == .05


def test_local_journal_retry_and_concurrent_run_guard_do_not_call_provider(tmp_path, monkeypatch):
    writes = []

    def flaky(path, value):
        writes.append(path)
        if len(writes) < 3:
            raise PermissionError("temporary file lock")
        write_json(path, value)

    monkeypatch.setattr("backyard_birds.art_library.write_json", flaky)
    monkeypatch.setattr("backyard_birds.art_library.time.sleep", lambda _: None)
    manifest = tmp_path / "plan.json"
    _save(manifest, {"test": True})
    assert len(writes) == 3 and json.loads(manifest.read_text()) == {"test": True}
    with _lock(manifest), pytest.raises(FileExistsError), _lock(manifest):
        pytest.fail("second process must not enter")


def test_selected_sunburst_supersedes_legacy_models_but_never_rejected_art(tmp_path, monkeypatch):
    from dataclasses import replace

    from backyard_birds.fixture import load_fixture
    from backyard_birds.native_art import dashboard_master
    from backyard_birds.renderer import render_backyard

    name = "Colaptes auratus"
    catalog = IllustrationCatalog(tmp_path / "art")
    old = candidate(catalog, name, model="legacy/model")
    catalog.review(name, old, approve=True, reviewer="test", notes="test",
                   field_marks=True, license_checked=True, native_preview=True)
    new = candidate(catalog, name)
    write_json(catalog.directory(name) / "generated.json",
               {"id": new, "display_policy": "owner-enabled-immediate"})
    assert catalog.selected_sunburst(name)[1]["id"] == new
    assert catalog.resolve(name)[1] == "Generated engraving"
    assert dashboard_master(name, catalog.root).size == (1024, 1024)
    monkeypatch.setattr("backyard_birds.renderer.bundled_illustration", lambda *a, **k:
                        pytest.fail("must not silently fall back to an older bundled model"))
    day = replace(load_fixture(Path("fixtures/sample_day.json")), artwork_dir=catalog.root)
    render_backyard(day)
    catalog.review(name, new, approve=False, reviewer="test", notes="reject", field_marks=False,
                   license_checked=False, native_preview=False)
    assert catalog.selected_sunburst(name) is None
    assert catalog.resolve(name)[1] == "Reviewed illustration"


def test_failed_requests_stop_new_submissions_without_paid_retry(tmp_path, monkeypatch):
    catalog = IllustrationCatalog(tmp_path / "art")
    plan = plan_library([{"scientific_name": name, "common_name": "test"} for name in
                         ["Corvus brachyrhynchos", "Colaptes auratus"]], catalog, catalog)
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    ledger = tmp_path / "ledger.sqlite3"
    SpendLedger(ledger).reserve("seed", total_usd="30", attempt_usd=".25", max_attempts=1)
    calls = []

    def fail(job, *args):
        calls.append(job["budget_id"])
        raise ValueError("provider failure with private detail")

    monkeypatch.setattr("backyard_birds.art_library._generate", fail)
    report = run_library(path, catalog, catalog, ledger, total_usd="30", key="test", execute=True)
    assert len(calls) == 2  # Only the two already-in-flight attempts.
    assert sum(j["state"] == "pending" for j in report["jobs"]) == 2
    assert sum(j["state"] == "failed" for j in report["jobs"]) == 2
    assert "private detail" not in path.read_text()


def test_plan_deduplicates_names_and_checks_whole_reservation_before_network(tmp_path, monkeypatch):
    catalog = IllustrationCatalog(tmp_path / "art")
    row = {"scientific_name": "Corvus brachyrhynchos", "common_name": "American Crow"}
    plan = plan_library([row, row], catalog, catalog)
    assert len(plan["jobs"]) == 2
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    ledger = tmp_path / "ledger.sqlite3"
    for i, amount in enumerate(["10", "10", "9.75"]):
        SpendLedger(ledger).reserve(f"old-{i}", total_usd="30", attempt_usd=amount, max_attempts=1)
    monkeypatch.setattr("backyard_birds.art_library._generate", lambda *a: pytest.fail())
    with pytest.raises(ValueError, match="Remaining"):
        run_library(path, catalog, catalog, ledger, total_usd="30", key="test", execute=True)
    assert not path.with_suffix(".lock").exists()
