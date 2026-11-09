"""Single authorized token-priced experiment; never a general token-billing bypass."""

import base64
import io
import json

import httpx
import pytest
from PIL import Image

from backyard_birds.illustration_jobs import OpenRouterStudio
from backyard_birds.illustrations import IllustrationCatalog
from backyard_birds.missing_art import ensure_engraving
from backyard_birds.premium_trial import MODEL


def settings():
    return {"scientific_name": "Zonotrichia albicollis", "model": MODEL, "input_mode": "text",
            "pricing_mode": "token_trial", "token_trial_authorized": True,
            "size": "1024x1024", "quality": "high", "budget_id": "premium-test",
            "total_usd": "1.00", "per_attempt_usd": "0.25", "max_attempts": 1}


def provider(rate=0.00003, cost=0.07):
    requests = []
    buffer = io.BytesIO()
    Image.new("RGB", (1024, 1024), "white").save(buffer, format="PNG")

    def handle(request):
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(200, json={"data": [{
                "b64_json": base64.b64encode(buffer.getvalue()).decode()}],
                "usage": {"cost": cost, "completion_tokens": 2000}})
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": MODEL, "architecture": {
                "input_modalities": ["text", "image"], "output_modalities": ["image"]}}]})
        return httpx.Response(200, json={"endpoints": [{"provider_tag": "openai",
            "supported_parameters": {"quality": {"values": ["high"]},
                                     "output_format": {"values": ["png"]}},
            "pricing": [{"billable": "input_text", "unit": "token", "cost_usd": 0.000005},
                        {"billable": "output_image", "unit": "token", "cost_usd": rate}]}]})
    return httpx.Client(transport=httpx.MockTransport(handle)), requests


def test_premium_trial_is_fixed_size_one_attempt_and_keeps_actual_billing(tmp_path):
    client, requests = provider()
    catalog = IllustrationCatalog(tmp_path)
    studio = OpenRouterStudio(catalog, client=client)
    identifier = studio.generate(settings(), enabled=True, key="test-secret")
    _, metadata = catalog.candidate(settings()["scientific_name"], identifier)
    submitted = json.loads(requests[-1].content)
    assert submitted["size"] == "1024x1024" and submitted["quality"] == "high"
    assert "resolution" not in submitted and "input_references" not in submitted
    assert submitted["provider"]["allow_fallbacks"] is False
    assert "restrained stippling" in submitted["prompt"]
    assert metadata["generation"]["allocated_usd"] == "0.25"
    assert metadata["generation"]["reported_usd"] == 0.07
    assert metadata["status"] == "pending" and "test-secret" not in json.dumps(metadata)
    with pytest.raises(ValueError, match="exhausted"):
        studio.generate(settings(), enabled=True, key="test-secret")
    assert sum(r.method == "POST" for r in requests) == 1


@pytest.mark.parametrize("override", [{"token_trial_authorized": False}, {"max_attempts": 2},
                                      {"quality": "auto"}, {"size": "2048x2048"},
                                      {"input_mode": "reference"}, {"per_attempt_usd": "0.10"}])
def test_other_premium_conditions_are_rejected_before_requests(tmp_path, override):
    client, requests = provider()
    with pytest.raises(ValueError):
        OpenRouterStudio(IllustrationCatalog(tmp_path), client=client).generate(
            settings() | override, enabled=True, key="test")
    assert requests == []


def test_rate_increase_blocks_premium_spend_and_trial_cannot_be_auto_refresh(tmp_path):
    client, requests = provider(rate=0.000031)
    catalog = IllustrationCatalog(tmp_path)
    with pytest.raises(ValueError, match="rates"):
        OpenRouterStudio(catalog, client=client).generate(settings(), enabled=True, key="test")
    assert not any(r.method == "POST" for r in requests)
    with pytest.raises(ValueError, match="standalone"):
        ensure_engraving("Turdus migratorius", catalog, settings(), key="test")


def test_selected_sunburst_generation_is_disabled_without_new_authorization(tmp_path):
    client, requests = provider()
    job = settings() | {"pricing_mode": "token_budget", "token_generation_authorized": False}
    with pytest.raises(ValueError, match="authorization"):
        OpenRouterStudio(IllustrationCatalog(tmp_path), client=client).generate(
            job, enabled=True, key="test")
    assert requests == []


def test_waterbird_pose_keeps_full_body_and_avoids_perching(tmp_path):
    client, requests = provider()
    studio = OpenRouterStudio(IllustrationCatalog(tmp_path), client=client)
    studio.generate(settings() | {"scientific_name": "Anas crecca",
                                  "pose": "standing-waterbird"}, enabled=True, key="test")
    prompt = json.loads(requests[-1].content)["prompt"]
    assert "both webbed feet fully visible" in prompt and "perched" not in prompt
    assert "every tail feather" in prompt


def test_sunburst_cache_miss_can_generate_once_with_separate_authorization(tmp_path, monkeypatch):
    import backyard_birds.missing_art as missing

    client, requests = provider()
    catalog = IllustrationCatalog(tmp_path / "illustrations")
    monkeypatch.setattr(missing, "OpenRouterStudio",
                        lambda c, ledger_path=None: OpenRouterStudio(c, client=client))
    job = settings() | {"pricing_mode": "token_budget", "token_generation_authorized": True}
    name = "Turdus migratorius"
    assert ensure_engraving(name, catalog, job, key="test") == "generated"
    assert ensure_engraving(name, catalog, job) == "cached"
    assert sum(r.method == "POST" for r in requests) == 1
    pointer = json.loads((catalog.directory(name) / "generated.json").read_text())
    _, metadata = catalog.candidate(name, pointer["id"])
    assert metadata["generation"]["model"] == MODEL
    assert metadata["generation"]["pricing_mode"] == "token_budget"
    assert metadata["status"] == "pending"


def test_unreported_or_excessive_premium_bill_never_activates_art(tmp_path):
    for index, cost in enumerate((None, 0.26)):
        client, _ = provider(cost=cost)
        catalog = IllustrationCatalog(tmp_path / str(index))
        with pytest.raises(ValueError, match="cost|allocation"):
            OpenRouterStudio(catalog, client=client).generate(settings(), enabled=True, key="test")
        assert catalog.resolve(settings()["scientific_name"]) is None
