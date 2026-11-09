"""Explicit missing-art generation: cache reuse, bounded failures and honest fallbacks."""

import json
from datetime import UTC, datetime, timedelta

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.illustrations import IllustrationCatalog
from backyard_birds.missing_art import ensure_engraving
from backyard_birds.sync import render_snapshot

NAME = "Zonotrichia albicollis"


@pytest.fixture(autouse=True)
def force_runtime_catalog_lookup(monkeypatch):
    # Exercise catalog misses independently of accepted bundled species.
    monkeypatch.setattr("backyard_birds.missing_art.bundled_illustration", lambda _: None)


def test_missing_engraving_is_generated_once_then_rendered_from_cache(tmp_path, monkeypatch):
    from test_illustrations import job, provider

    import backyard_birds.missing_art as missing
    from backyard_birds.illustration_jobs import OpenRouterStudio

    client, requests = provider(reference=False)
    catalog = IllustrationCatalog(tmp_path / "illustrations")
    monkeypatch.setattr(missing, "OpenRouterStudio",
                        lambda c, ledger_path=None: OpenRouterStudio(c, client=client))
    assert ensure_engraving(NAME, catalog, job(), key="test-key") == "generated"
    image, label = catalog.resolve(NAME, size=(386, 340))
    assert image.size == (386, 340) and label == "Generated engraving"
    assert not (catalog.directory(NAME) / "approved.json").exists()
    pointer = json.loads((catalog.directory(NAME) / "generated.json").read_text())
    _, metadata = catalog.candidate(NAME, pointer["id"])
    assert metadata["status"] == "pending" and metadata["review"] is None
    assert metadata["generation"]["prompt_version"].endswith("full-body")
    assert "input_references" not in json.loads(requests[-1].content)
    count = len(requests)
    assert ensure_engraving(NAME, catalog, job()) == "cached"  # Even without a key.
    assert len(requests) == count
    catalog.review(NAME, pointer["id"], approve=False, reviewer="Owner", notes="Reject test",
                   field_marks=False, license_checked=False, native_preview=True)
    assert catalog.resolve(NAME) is None


def test_failed_generation_cannot_retry_paid_post_on_next_refresh(tmp_path, monkeypatch):
    from test_illustrations import job, provider

    import backyard_birds.missing_art as missing
    from backyard_birds.illustration_jobs import OpenRouterStudio

    client, requests = provider(reference=False, status=400)
    catalog = IllustrationCatalog(tmp_path / "illustrations")
    monkeypatch.setattr(missing, "OpenRouterStudio",
                        lambda c, ledger_path=None: OpenRouterStudio(c, client=client))
    for _ in range(2):
        with pytest.raises(ValueError):
            ensure_engraving(NAME, catalog, job(), key="test")
    assert sum(r.method == "POST" for r in requests) == 1
    assert catalog.resolve(NAME) is None


@pytest.mark.parametrize("stale", [False, True])
def test_failed_or_stale_generation_keeps_useful_page_without_pending_art(
        tmp_path, monkeypatch, stale):
    from test_collection import collect_text

    now = datetime.now(UTC)
    origin = "http://birdnet.example.invalid"
    snapshot = Snapshot(origin, origin, now, now, "20261031", (
        Detection(1, now-timedelta(minutes=1), "White-throated Sparrow", NAME, 0.95),))
    calls = []

    def failed(name):
        calls.append(name)
        raise ValueError("No budget or provider unavailable")

    labels = collect_text(monkeypatch)
    render_snapshot(snapshot, tmp_path, stale=stale, prepare_artwork=failed)
    assert calls == ([] if stale else [NAME])
    assert "Illustration pending" not in labels
    assert "White-throated Sparrow" in labels and "Latest bird heard" in labels
    with Image.open(tmp_path / "backyard.png") as image:
        assert image.size == (800, 480) and image.mode == "1"
        assert zxingcpp.read_barcode(image.convert("L"))
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["artwork"] == ("local" if stale else "unavailable")
