"""Offline M5 acceptance: provenance, exact assets, review and bounded provider jobs."""

import base64
import io
import json
import sqlite3
from dataclasses import replace

import httpx
import pytest
import zxingcpp
from PIL import Image, ImageDraw

from backyard_birds.birdnet_images import BirdNETImages
from backyard_birds.fixture import load_fixture
from backyard_birds.illustration_jobs import OpenRouterStudio, SpendLedger
from backyard_birds.illustrations import ART_SIZE, IllustrationCatalog, derivative, species_key
from backyard_birds.renderer import render_backyard

NAME = "Colaptes auratus"


def raster(color="white"):
    image = Image.new("RGB", (320, 240), color)
    ImageDraw.Draw(image).ellipse((80, 30, 220, 200), outline="black", width=3)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def catalog(tmp_path):
    value = raster()
    source = tmp_path / "source.png"
    source.write_bytes(value)
    store = IllustrationCatalog(tmp_path / "illustrations")
    store.import_reference(NAME, source, source_url="https://example.invalid/photo",
                           license_id="CC0-1.0", credit="Test photographer",
                           license_url="https://creativecommons.org/publicdomain/zero/1.0/")
    return store


def job():
    return {"scientific_name": NAME, "model": "test/image-model", "resolution": "2K",
            "aspect_ratio": "3:4", "budget_id": "test-flicker", "total_usd": "0.20",
            "per_attempt_usd": "0.10", "max_attempts": 2}


def provider(*, price=0.04, reference=True, status=200, payload=None, unit="image"):
    requests = []

    def handle(request):
        requests.append(request)
        if request.method == "GET" and request.url.path.endswith("/images/models"):
            return httpx.Response(200, json={"data": [{"id": "test/image-model", "architecture": {
                "input_modalities": ["text", "image"], "output_modalities": ["image"]}}]})
        if request.method == "GET":
            caps = {"resolution": {"values": ["2K"]}, "aspect_ratio": {"values": ["3:4"]}}
            if reference:
                caps["input_references"] = {"max": 1}
            return httpx.Response(200, json={"endpoints": [{"provider_tag": "test",
                "supported_parameters": caps,
                "pricing": [{"billable": "output_image", "unit": unit, "cost_usd": price}]}]})
        assert request.method == "POST" and request.url.path.endswith("/images")
        if status != 200:
            return httpx.Response(status, json={"error": {"message": "invalid resolution"}})
        return httpx.Response(200, json=payload or {"data": [{
            "b64_json": base64.b64encode(raster()).decode()}], "usage": {"cost": 0.04}})
    return httpx.Client(transport=httpx.MockTransport(handle)), requests


def test_reference_original_and_derivative_are_preserved(tmp_path):
    store = catalog(tmp_path)
    assert (store.directory(NAME) / "reference.original").read_bytes() == raster()
    image, caption = store.resolve(NAME)
    assert image.mode == "1" and image.size == ART_SIZE and caption == "Reference photograph"
    assert store.resolve("") is None
    with pytest.raises(ValueError, match="already exists"):
        store.import_reference(NAME, tmp_path / "source.png", source_url="https://example.invalid/x",
                               license_id="CC0-1.0", credit="Test", license_url="https://example.org")


@pytest.mark.parametrize("name", ["../../private", "Colaptes/auratus", "Colaptes", "", "a b c"])
def test_species_paths_cannot_escape_catalog(name):
    with pytest.raises(ValueError):
        species_key(name)


def test_candidates_never_display_until_reviewed_and_regeneration_keeps_approval(tmp_path):
    store = catalog(tmp_path)
    first = store.add_candidate(NAME, raster(), generation={"model": "test"})
    assert store.resolve(NAME)[1] == "Reference photograph"


    with pytest.raises(ValueError, match="field-mark"):
        store.review(NAME, first, approve=True, reviewer="Owner", notes="not inspected",
                     field_marks=False, license_checked=True, native_preview=True)
    store.review(NAME, first, approve=True, reviewer="Owner", notes="Synthetic test only",
                 field_marks=True, license_checked=True, native_preview=True)
    assert store.resolve(NAME)[1] == "Reviewed illustration"
    second = store.add_candidate(NAME, raster("gray"), generation={"model": "test"})
    pointer = json.loads((store.directory(NAME) / "approved.json").read_text())
    assert pointer["id"] == first
    store.review(NAME, second, approve=False, reviewer="Owner", notes="Synthetic rejection",
                 field_marks=False, license_checked=True, native_preview=True)
    assert store.resolve(NAME)[1] == "Reviewed illustration"
    path, _ = store.candidate(NAME, first)
    (path / "display-1bit.png").write_bytes(b"corrupt")
    assert store.resolve(NAME)[1] == "Reference photograph"


def test_reapproval_keeps_prior_owner_feedback_and_records_native_size(tmp_path):
    store = catalog(tmp_path)
    identifier = store.add_candidate(NAME, raster(), generation={"model": "test"})
    store.review(NAME, identifier, approve=False, reviewer="Owner", notes="Make the bird larger",
                 field_marks=False, license_checked=False, native_preview=True)
    store.review(NAME, identifier, approve=True, reviewer="Owner", notes="Expanded art accepted",
                 field_marks=True, license_checked=True, native_preview=True)
    _, metadata = store.candidate(NAME, identifier)
    assert [r["decision"] for r in metadata["reviews"]] == ["rejected", "approved"]
    assert metadata["reviews"][-1]["native_size"] == [386, 340]


def test_licensed_birdnet_reference_uses_named_species_and_proxy_only(tmp_path):
    requests = []

    def handler(request):
        requests.append(request)
        assert request.method == "GET" and request.url.params["name"] == NAME
        assert request.url.host == "birdnet.invalid"
        if request.url.path.endswith("/info"):
            return httpx.Response(200, json={"authorName": "Photographer", "authorURL": "",
                "licenseName": "CC0 1.0 Universal",
                "licenseURL": "https://creativecommons.org/publicdomain/zero/1.0/",
                "sourceProvider": "existing-provider"})
        return httpx.Response(200, content=raster(), headers={"content-type": "image/png"})
    store = IllustrationCatalog(tmp_path / "illustrations")
    metadata = BirdNETImages("http://birdnet.invalid", client=httpx.Client(
        transport=httpx.MockTransport(handler))).fetch(store, NAME)
    assert metadata["license"] == "CC0-1.0"
    assert metadata["retrieval"]["system"] == "BirdNET-Go" and len(requests) == 2
    assert metadata["credit"] == "Photographer"
    cached = BirdNETImages("http://birdnet.invalid", client=httpx.Client(
        transport=httpx.MockTransport(lambda _: pytest.fail("cached reference went online"))))
    assert cached.fetch(store, NAME) == metadata


@pytest.mark.parametrize("response", [
    httpx.Response(404), httpx.Response(503), httpx.Response(302),
    httpx.Response(200, json={"authorName": "Test", "licenseName": "All Rights Reserved",
                            "licenseURL": "https://example.invalid/rights"}),
])
def test_missing_or_unlicensed_birdnet_images_are_not_sent_onward(tmp_path, response):
    requests = []

    def handler(request):
        requests.append(request)
        return response
    with pytest.raises(ValueError):
        BirdNETImages("http://birdnet.invalid", client=httpx.Client(
            transport=httpx.MockTransport(handler))).fetch(IllustrationCatalog(tmp_path), NAME)
    assert len(requests) == 1


def test_generation_is_explicit_cached_pending_and_has_no_secret_metadata(tmp_path):
    store = catalog(tmp_path)
    client, requests = provider()
    studio = OpenRouterStudio(store, client=client)
    with pytest.raises(ValueError, match="disabled"):
        studio.generate(job(), enabled=False, key="test-secret")
    assert requests == []
    identifier = studio.generate(job(), enabled=True, key="test-secret")
    _, metadata = store.candidate(NAME, identifier)
    assert metadata["status"] == "pending" and metadata["generation"]["reported_usd"] == 0.04
    assert "test-secret" not in json.dumps(metadata)
    assert store.resolve(NAME)[1] == "Reference photograph"
    submitted = json.loads(requests[-1].content)
    assert submitted["provider"] == {"only": ["test"], "allow_fallbacks": False}
    assert submitted["input_references"][0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert "No labels" in submitted["prompt"] and NAME in submitted["prompt"]
    assert "entire animal must be visible" in submitted["prompt"]
    assert "No close-up portrait" in submitted["prompt"]


def test_text_only_generation_uses_owner_prompt_without_a_photo(tmp_path):
    store = IllustrationCatalog(tmp_path / "illustrations")
    client, requests = provider(reference=False)
    settings = job() | {"input_mode": "text"}
    identifier = OpenRouterStudio(store, client=client).generate(
        settings, enabled=True, key="test-secret")
    submitted = json.loads(requests[-1].content)
    assert "input_references" not in submitted
    assert "386 x 340" in submitted["prompt"] and NAME in submitted["prompt"]
    assert "controlled feather hatching, and no labels." in submitted["prompt"]
    assert "entire animal must be visible" in submitted["prompt"]
    assert "No close-up portrait" in submitted["prompt"]
    assert "clear white margin" in submitted["prompt"]
    assert not (store.directory(NAME) / "reference.json").exists()
    path, metadata = store.candidate(NAME, identifier)
    assert metadata["source"]["kind"] == "text_prompt"
    assert metadata["generation"]["source_sha256"] is None
    assert metadata["generation"]["transport_sha256"] is None
    assert metadata["status"] == "pending" and store.resolve(NAME) is None
    assert "test-secret" not in json.dumps(metadata)
    store.review(NAME, identifier, approve=True, reviewer="Test owner", notes="Synthetic only",
                 field_marks=True, license_checked=True, native_preview=True)
    assert store.resolve(NAME, size=(386, 340))[0].size == (386, 340)
    # A modified prompt cannot silently inherit the recorded provenance hash.
    metadata = json.loads((path / "candidate.json").read_text())
    metadata["generation"]["prompt"] = "changed prompt"
    (path / "candidate.json").write_text(json.dumps(metadata))
    assert store.resolve(NAME) is None


@pytest.mark.parametrize("override", [
    {"input_mode": "unknown"},
    {"input_mode": "text", "reference_notes": "photo correction"},
    {"input_mode": "text", "reference_sha256": "fabricated"},
])
def test_bad_text_mode_inputs_fail_without_network_or_spend(tmp_path, override):
    client, requests = provider()
    with pytest.raises(ValueError):
        OpenRouterStudio(IllustrationCatalog(tmp_path), client=client).generate(
            job() | override, enabled=True, key="test")
    assert requests == [] and not (tmp_path / "spend.sqlite3").exists()


@pytest.mark.parametrize("price,reference", [(0.11, True), (0.04, False)])
def test_capability_and_price_preflight_cannot_submit_paid_job(tmp_path, price, reference):
    client, requests = provider(price=price, reference=reference)
    with pytest.raises(ValueError):
        OpenRouterStudio(catalog(tmp_path), client=client).generate(job(), enabled=True, key="test")
    assert not any(r.method == "POST" for r in requests)


@pytest.mark.parametrize("unit", ["token", "megapixel"])
def test_unbounded_pricing_units_fail_before_spend(tmp_path, unit):
    client, requests = provider(unit=unit)
    with pytest.raises(ValueError, match="flat price"):
        OpenRouterStudio(catalog(tmp_path), client=client).generate(job(), enabled=True, key="test")
    assert not any(r.method == "POST" for r in requests)


def test_paid_failures_have_no_automatic_retry_and_exhaust_persistent_reservations(tmp_path):
    store = catalog(tmp_path)
    client, requests = provider(status=400)
    studio = OpenRouterStudio(store, client=client)
    for _ in range(2):
        with pytest.raises(ValueError, match="HTTP 400"):
            studio.generate(job(), enabled=True, key="test")
    with pytest.raises(ValueError, match="exhausted"):
        studio.generate(job(), enabled=True, key="test")
    assert sum(r.method == "POST" for r in requests) == 2
    with sqlite3.connect(store.root / "spend.sqlite3") as connection:
        balance = connection.execute("SELECT reserved, attempts FROM budgets").fetchone()
        assert balance == (200000, 2)


def test_budget_cannot_change_on_restart(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.sqlite3")
    ledger.reserve("test", total_usd="1", attempt_usd="0.1", max_attempts=3)
    with pytest.raises(ValueError, match="silently changed"):
        ledger.reserve("test", total_usd="2", attempt_usd="0.1", max_attempts=3)


def test_new_job_id_cannot_bypass_overall_studio_cap(tmp_path):
    ledger = SpendLedger(tmp_path / "spend.sqlite3")
    ledger.reserve("first", total_usd="0.10", attempt_usd="0.10", max_attempts=1)
    with pytest.raises(ValueError, match="Overall"):
        ledger.reserve("new-id", total_usd="0.10", attempt_usd="0.10", max_attempts=1)


def test_known_provider_resolution_limit_precedes_every_network_call(tmp_path):
    client, requests = provider()
    settings = job() | {"model": "bytedance-seed/seedream-4.5", "resolution": "1K"}
    with pytest.raises(ValueError, match="2K or 4K"):
        OpenRouterStudio(catalog(tmp_path), client=client).generate(
            settings, enabled=True, key="test")
    assert requests == []


def test_field_mark_corrections_are_bound_to_the_exact_reference(tmp_path):
    store = catalog(tmp_path)
    client, requests = provider()
    settings = job() | {"reference_notes": "Preserve the plain cheek", "reference_sha256": "wrong"}
    with pytest.raises(ValueError, match="different reference"):
        OpenRouterStudio(store, client=client).generate(settings, enabled=True, key="test")
    assert requests == []
    settings["reference_sha256"] = store.reference(NAME)["sha256"]
    identifier = OpenRouterStudio(store, client=client).generate(settings, enabled=True, key="test")
    _, metadata = store.candidate(NAME, identifier)
    assert metadata["generation"]["reference_notes"] == "Preserve the plain cheek"


@pytest.mark.parametrize("payload", [
    {"data": []}, {"data": [{"b64_json": "not base64"}]},
    {"data": [{"b64_json": base64.b64encode(b"not an image").decode()}]},
])
def test_invalid_generation_cannot_promote_or_overwrite(tmp_path, payload):
    store = catalog(tmp_path)
    client, _ = provider(payload=payload)
    with pytest.raises((ValueError, OSError)):
        OpenRouterStudio(store, client=client).generate(job(), enabled=True, key="test")
    assert not (store.directory(NAME) / "approved.json").exists()


def test_artwork_renderer_keeps_one_bit_native_qr_and_offline_behavior(tmp_path, monkeypatch):
    from test_collection import ROOT

    store = catalog(tmp_path)
    day = replace(load_fixture(ROOT / "fixtures/sample_day.json"), artwork_dir=store.root)
    monkeypatch.setattr(httpx.Client, "request", lambda *a, **k: pytest.fail("render went online"))
    image = render_backyard(day)
    assert image.size == (800, 480) and image.mode == "1"
    assert zxingcpp.read_barcode(image.convert("L")).text == day.qr_target
    assert derivative(raster()).size == ART_SIZE


def test_owner_approved_flicker_is_bundled_at_the_large_native_size():
    from backyard_birds.artwork import bundled_illustration

    image, label = bundled_illustration(NAME)
    assert image.mode == "1" and image.size == (386, 340)
    assert label == "Reviewed illustration"
    assert bundled_illustration("Corvus brachyrhynchos") is None
