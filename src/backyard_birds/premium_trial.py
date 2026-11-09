"""Bounded Sunburst jobs with separate trial and reusable-generation authorization."""

import base64
from datetime import UTC, datetime

from backyard_birds.illustration_jobs import (
    TEXT_PROMPT,
    TEXT_PROMPT_VERSION,
    OpenRouterStudio,
    SpendLedger,
    money,
)
from backyard_birds.illustrations import decode_image, species_key

MODEL = "openai/gpt-image-2.6-sunburst"


def generate_sunburst_trial(studio: OpenRouterStudio, job: dict, key: str) -> str:
    """Reserve the approved $0.25 allocation; retain actual token billing for inspection."""
    authorization = {"token_trial": "token_trial_authorized",
                     "token_budget": "token_generation_authorized"}.get(job.get("pricing_mode"))
    portrait = job.get("art_direction") == "audubon-botanical-watercolor-v2"
    if (authorization is None or job.get("model") != MODEL or job.get("input_mode") != "text"
            or job.get("size") not in ({"1024x1536"} if portrait else {"1024x1024"})
            or job.get("quality") != "high"
            or (portrait and job.get("portrait_generation_authorized") is not True)
            or job.get(authorization) is not True
            or money(job["per_attempt_usd"]) != 250_000 or job["max_attempts"] != 1
            or job.get("pose", "perched") not in {
                "perched", "standing-waterbird", "standing-ground-bird", "clinging-trunk"}
            or job.get("reference_notes") or job.get("reference_sha256")):
        raise ValueError("Premium trial requires explicit single-attempt text-only authorization")
    name = job["scientific_name"]
    species_key(name)
    if studio.client is None:
        import httpx

        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return _submit(studio, client, job, key)
    return _submit(studio, studio.client, job, key)


def _submit(studio, client, job, key):
    model = job["model"]
    models = studio._json(client, "GET", "/images/models", key=key)
    record = next((r for r in models["data"] if r["id"] == model), None)
    if (record is None or "text" not in record["architecture"]["input_modalities"]
            or "image" not in record["architecture"]["output_modalities"]):
        raise ValueError("Premium model is unavailable")
    endpoints = studio._json(client, "GET", f"/images/models/{model}/endpoints", key=key)
    rates = {"input_text": 5, "input_image": 8, "output_image": 30}  # Microdollars/token.
    eligible = []
    for endpoint in endpoints["endpoints"]:
        caps = endpoint.get("supported_parameters", {})
        if (not endpoint.get("provider_tag")
                or "high" not in caps.get("quality", {}).get("values", [])
                or "png" not in caps.get("output_format", {}).get("values", [])
                or caps.get("n", {}).get("min", 1) > 1
                or caps.get("n", {}).get("max", 1) < 1
                or caps.get("input_references", {}).get("min", 0) > 0):
            continue
        seen = set()
        for price in endpoint.get("pricing", []):
            kind = price.get("billable")
            if (kind not in rates or kind in seen or price.get("unit") != "token"
                    or price.get("variant") or not 0 < money(price["cost_usd"]) <= rates[kind]):
                break
            seen.add(kind)
        else:
            if {"input_text", "output_image"} <= seen:
                eligible.append(endpoint)
    if not eligible:
        raise ValueError("Premium endpoint rates/capabilities exceed the authorized trial")
    endpoint = min(eligible, key=lambda r: r["provider_tag"])
    portrait = job.get("art_direction") == "audubon-botanical-watercolor-v2"
    if portrait:
        from backyard_birds.art_plate import art_prompt

        if "2:3" not in endpoint.get("supported_parameters", {}).get(
                "aspect_ratio", {}).get("values", []):
            raise ValueError("Portrait model endpoint must explicitly support 2:3")
        prompt = art_prompt(job["scientific_name"])
    else:
        prompt = TEXT_PROMPT.format(scientific_name=job["scientific_name"])
    if job.get("pose") == "standing-waterbird":
        prompt = prompt.replace("perched on a minimal branch", "standing naturally on a small "
                                "patch of dry shoreline, with both webbed feet fully visible")
    elif job.get("pose") == "standing-ground-bird":
        prompt = prompt.replace("perched on a minimal branch", "standing naturally on the ground "
                                "in appropriate habitat, both anatomically correct feet visible")
    elif job.get("pose") == "clinging-trunk":
        prompt = prompt.replace("perched on a minimal branch", "clinging naturally with both "
                                "feet to vertical rough bark, never perched on a horizontal twig")
    if portrait and job.get("pose", "perched") != "perched":
        prompt += {"standing-waterbird": " Pose: standing in suitable shoreline habitat, with "
                   "both webbed feet visible. Do not perch on branches.",
                   "standing-ground-bird": " Pose: standing naturally on the ground or shoreline "
                   "with correct species-specific feet visible. Do not perch on branches.",
                   "clinging-trunk": " Pose: clinging with both feet to vertical rough bark, "
                   "never perching on a horizontal branch."}[job["pose"]]
    SpendLedger(studio.ledger_path).reserve(job["budget_id"], total_usd=job["total_usd"],
                                          attempt_usd=job["per_attempt_usd"], max_attempts=1)
    result = studio._json(client, "POST", "/images", key=key, payload={
        "model": model, "prompt": prompt, "size": job["size"], "quality": "high", "n": 1,
        "output_format": "png", "background": "opaque",
        "provider": {"only": [endpoint["provider_tag"]], "allow_fallbacks": False}})
    usage = result.get("usage", {})
    actual = usage.get("cost")
    if actual is None or money(actual) > money(job["per_attempt_usd"]):
        raise ValueError("Premium cost missing or exceeded allocation; stop and inspect billing")
    data = result.get("data", [])
    if len(data) != 1 or not isinstance(data[0].get("b64_json"), str):
        raise ValueError("Premium trial did not return exactly one image")
    value = base64.b64decode(data[0]["b64_json"], validate=True)
    if decode_image(value).size != tuple(map(int, job["size"].split("x"))):
        raise ValueError("Premium trial returned unexpected dimensions")
    generation = {"model": model, "provider": endpoint["provider_tag"], "input_mode": "text",
                  "prompt": prompt, "prompt_version": (
                      "audubon-botanical-watercolor-v2" if portrait else TEXT_PROMPT_VERSION),
                  "pricing_mode": job["pricing_mode"], "allocated_usd": job["per_attempt_usd"],
                  "reported_usd": actual, "budget_id": job["budget_id"],
                  "size": job["size"], "quality": "high",
                  "pose": job.get("pose", "perched"),
                  "usage": {k: usage[k] for k in
                            ("prompt_tokens", "completion_tokens", "total_tokens")
                            if k in usage and type(usage[k]) is int},
                  "capabilities_checked_at": datetime.now(UTC).isoformat()}
    return studio.catalog.add_candidate(job["scientific_name"], value, generation=generation)
