"""Opt-in OpenRouter image jobs with live capability checks and persistent spend reservations."""

import base64
import io
import json
import os
import re
import sqlite3
from datetime import UTC, datetime
from decimal import ROUND_CEILING, Decimal, InvalidOperation
from pathlib import Path

import httpx

from backyard_birds.illustrations import IllustrationCatalog, decode_image, digest, species_key

API = "https://openrouter.ai/api/v1"


class StudioError(ValueError):
    """Controlled diagnostic with no request headers or upstream response body."""


PROMPT_VERSION = "ornithological-plate-v3-feather-full-body"
TEXT_PROMPT_VERSION = "owner-text-386x340-v3-feather-full-body"
FINE_DETAIL = (
    " Use fine directional feather-barb lines, separated hatching and restrained stippling "
    "for soft form shadows. Preserve small white gaps between feather groups and clear species "
    "field marks. Avoid large featureless black masses except naturally black markings. "
    "Make the bird large within the composition with modest white margins, keeping its complete "
    "silhouette visible. Preserve subtle grayscale antialiasing in the master; do not apply "
    "digital dithering, a halftone screen or paper texture. "
    "Native conversion is handled separately."
)
FULL_BODY = (
    " Show one whole bird in a full-body side or three-quarter view perched on a minimal branch. "
    "The entire animal must be visible: head, bill tip, body, both legs and feet, and every "
    "tail feather through its tip. Leave a clear white margin around the whole bird. "
    "No close-up portrait, headshot, bust, cropped body, cropped feet or cropped tail. "
    "Fit the whole animal inside the 386 x 340 composition; do not zoom in to fill it."
)
STYLE_PROMPT = (
    "Illustrate the bird in the reference photograph as a faithful scientific natural-history "
    "plate of {scientific_name}. Preserve the reference bird's sex, geographic form, silhouette, "
    "bill, head pattern, breast markings, wing and tail pattern, proportions and anatomy. "
    "Do not add field marks from another sex or geographic form. Traditional black ink engraving, "
    "restrained cross-hatching, bold readable contours at a final size of 386 by 340 pixels. "
    "One whole bird, completely visible, in a natural side or three-quarter pose on a minimal "
    "branch. Pure white background. No labels, text, borders, logos or watermarks. "
    "No extra toes, wings, legs or tail feathers. Do not create a dashboard."
) + FULL_BODY + FINE_DETAIL
TEXT_PROMPT = (
    "Create a lineart black and white image of {scientific_name} in the style of a field "
    "guide engraving optimized for an e-ink display optimized for a 386 x 340. "
    "The engraving instructions: black ink, white background, readable contours, "
    "controlled feather hatching, and no labels."
) + FULL_BODY + FINE_DETAIL


def money(value: object) -> int:
    """Integer microdollars, rounded conservatively up; no floating-point budget drift."""
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount < 0:
            raise ValueError
        return int((amount * 1_000_000).to_integral_value(rounding=ROUND_CEILING))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid nonnegative USD amount") from exc


class SpendLedger:
    def __init__(self, path: Path):
        self.path = path

    def reserve(self, budget_id: str, *, total_usd: object, attempt_usd: object,
                max_attempts: int) -> None:
        total, attempt = money(total_usd), money(attempt_usd)
        if (not re.fullmatch(r"[a-z0-9-]{1,80}", budget_id)
                or not 0 < attempt <= min(total, 10_000_000) or total > 30_000_000
                or type(max_attempts) is not int or not 1 <= max_attempts <= 3):
            raise ValueError("A budget ID, total cap up to $30, attempt cap up to $10, "
                             "and 1–3 attempts are required")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS budgets "
                               "(id TEXT PRIMARY KEY, cap INTEGER, attempt_cap INTEGER, "
                               "max_attempts INTEGER, reserved INTEGER, attempts INTEGER)")
            connection.execute("CREATE TABLE IF NOT EXISTS studio_budget "
                               "(id INTEGER PRIMARY KEY CHECK(id=1), cap INTEGER NOT NULL)")
            connection.execute("BEGIN IMMEDIATE")
            overall = connection.execute("SELECT cap FROM studio_budget WHERE id=1").fetchone()
            if overall is None:
                connection.execute("INSERT INTO studio_budget VALUES (1,?)", (total,))
            elif overall[0] != total:
                raise ValueError("The overall studio budget cannot be silently changed")
            used = connection.execute("SELECT COALESCE(SUM(reserved),0) FROM budgets").fetchone()[0]
            if used + attempt > total:
                raise ValueError("Overall illustration budget exhausted")
            row = connection.execute("SELECT * FROM budgets WHERE id=?", (budget_id,)).fetchone()
            if row is None:
                connection.execute("INSERT INTO budgets VALUES (?,?,?,?,0,0)",
                                   (budget_id, total, attempt, max_attempts))
                reserved, attempts = 0, 0
            else:
                if row[1:4] != (total, attempt, max_attempts):
                    raise ValueError("An existing job budget cannot be silently changed")
                reserved, attempts = row[4:6]
            if reserved + attempt > total or attempts >= max_attempts:
                raise ValueError("Illustration job budget or attempt limit exhausted")
            connection.execute("UPDATE budgets SET reserved=reserved+?, attempts=attempts+1 "
                               "WHERE id=?", (attempt, budget_id))
        # Never refund an ambiguous network failure automatically; a retry may already be billed.


class OpenRouterStudio:
    def __init__(self, catalog: IllustrationCatalog, *, client: httpx.Client | None = None,
                 ledger_path: Path | None = None):
        self.catalog, self.client = catalog, client
        self.ledger_path = ledger_path or catalog.root / "spend.sqlite3"

    @staticmethod
    def _json(client: httpx.Client, method: str, path: str, *, key: str,
              payload: dict | None = None) -> dict:
        try:
            with client.stream(method, API + path, headers={"Authorization": "Bearer " + key},
                               json=payload, timeout=120 if method == "POST" else 15) as response:
                if response.status_code != 200:
                    # Keep only a short, redacted error message, never request headers/images.
                    detail = ""
                    if response.status_code == 400:
                        body = bytearray()
                        for chunk in response.iter_bytes():
                            body.extend(chunk[:16_385-len(body)])
                            if len(body) > 16_384:
                                break
                        if len(body) <= 16_384:
                            try:
                                error = json.loads(body).get("error", {})
                                message = str(error.get("message", ""))
                                message = re.sub(r"sk-[A-Za-z0-9_-]+", "[redacted]", message)
                                message = re.sub(r"data:[^\s\"']+", "[image]", message)
                                detail = ": " + message[:300] if message else ""
                            except (ValueError, TypeError, AttributeError):
                                pass
                    raise StudioError(f"OpenRouter returned HTTP {response.status_code}{detail}")
                if "application/json" not in response.headers.get("content-type", ""):
                    raise ValueError("OpenRouter did not return JSON")
                chunks, size = [], 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > 24 * 1024 * 1024:
                        raise ValueError("OpenRouter response exceeded its size limit")
                    chunks.append(chunk)
                data = json.loads(b"".join(chunks))
                if not isinstance(data, dict):
                    raise ValueError("OpenRouter returned an unexpected response")
                return data
        except httpx.HTTPError as exc:
            raise StudioError("OpenRouter request failed; no automatic paid retry") from exc

    def generate(self, job: dict, *, enabled: bool, key: str | None = None) -> str:
        if not enabled:
            raise ValueError("Image generation is disabled; explicitly enable this job")
        credential = (key or os.getenv("OPENROUTER_API_KEY", "")).strip()
        if not credential:
            raise ValueError("Configure an OpenRouter key locally before generating")
        # Validate all local inputs and license before the first external request.
        name, model = job["scientific_name"], job["model"]
        species_key(name)
        if not re.fullmatch(r"[a-z0-9.-]+/[a-z0-9._-]+", model):
            raise ValueError("Invalid model identifier")
        if job.get("pricing_mode") in {"token_trial", "token_budget"}:
            from backyard_birds.premium_trial import generate_sunburst_trial

            return generate_sunburst_trial(self, job, credential)
        if model == "bytedance-seed/seedream-4.5" and job["resolution"] not in {"2K", "4K"}:
            # OpenRouter currently advertises 1K, but the provider's documented minimum is 2K.
            raise ValueError("Seedream 4.5 requires 2K or 4K; reject unsupported 1K before billing")
        mode = job.get("input_mode", "reference")
        if mode not in {"reference", "text"}:
            raise ValueError("Input mode must be reference or text")
        reference, original = None, None
        if mode == "text":
            if job.get("reference_notes") or job.get("reference_sha256"):
                raise ValueError("Text-only generation cannot claim a reference image")
        else:
            reference = self.catalog.reference(name)
            if job.get("reference_sha256") and job["reference_sha256"] != reference["sha256"]:
                raise ValueError("The job's field-mark notes belong to a different reference image")
            original = (self.catalog.directory(name) / "reference.original").read_bytes()
            decode_image(original)
        if self.client is not None:
            return self._generate(self.client, job, credential, reference, original)
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return self._generate(client, job, credential, reference, original)

    def _generate(self, client: httpx.Client, job: dict, key: str,
                  reference: dict | None, original: bytes | None) -> str:
        name, model = job["scientific_name"], job["model"]
        text_only = job.get("input_mode") == "text"
        input_modality = "text" if text_only else "image"
        models = self._json(client, "GET", "/images/models", key=key)
        record = next((r for r in models["data"] if r["id"] == model), None)
        if (record is None
                or input_modality not in record["architecture"]["input_modalities"]
                or "image" not in record["architecture"]["output_modalities"]):
            raise ValueError("Model must support the requested input mode and image output")
        endpoints = self._json(client, "GET", f"/images/models/{model}/endpoints", key=key)
        eligible = []
        for endpoint in endpoints["endpoints"]:
            caps = endpoint.get("supported_parameters", {})
            if (not endpoint.get("provider_tag")
                    or (not text_only and caps.get("input_references", {}).get("max", 0) < 1)
                    or caps.get("input_references", {}).get("min", 0) > (0 if text_only else 1)
                    or caps.get("n", {}).get("min", 1) > 1
                    or caps.get("n", {}).get("max", 1) < 1
                    or job["resolution"] not in caps.get("resolution", {}).get("values", [])
                    or job["aspect_ratio"] not in caps.get("aspect_ratio", {}).get("values", [])):
                continue
            # Only fully understood flat per-image bills are accepted in M5. Unknown/token/
            # variant/megapixel pricing fails closed, rather than pretending to cap a token bill.
            quote = 0
            prices = endpoint.get("pricing", [])
            if not prices:
                continue
            for price in prices:
                if (price.get("unit") != "image" or price.get("variant")
                        or price.get("billable") not in {"output_image", "input_image",
                                                         "input_reference"}):
                    break
                cost = money(price["cost_usd"])
                if not text_only or price["billable"] == "output_image":
                    quote += cost
            else:
                if quote > 0 and quote <= money(job["per_attempt_usd"]):
                    eligible.append((quote, endpoint))
        if not eligible:
            raise ValueError("No compatible endpoint has a flat price within the cap")
        quote, endpoint = min(eligible, key=lambda pair: (pair[0], pair[1]["provider_tag"]))
        prompt = (TEXT_PROMPT if text_only else STYLE_PROMPT).format(scientific_name=name)
        reference_notes = job.get("reference_notes", "")
        if not isinstance(reference_notes, str) or len(reference_notes) > 1000:
            raise ValueError("Reference-specific review notes must be text under 1,000 characters")
        if reference_notes:
            if job.get("reference_sha256") != reference["sha256"]:
                raise ValueError("Reference-specific notes require the matching source-image hash")
            prompt += " Reference-specific review corrections: " + reference_notes
        # Convert to PNG only for transport; the unmodified licensed original remains on disk.
        payload = {"model": model, "prompt": prompt, "n": 1, "resolution": job["resolution"],
                   "aspect_ratio": job["aspect_ratio"],
                   "provider": {"only": [endpoint["provider_tag"]], "allow_fallbacks": False}}
        transport_hash = None
        if not text_only:
            buffer = io.BytesIO()
            decode_image(original).save(buffer, format="PNG")
            transport_hash = digest(buffer.getvalue())
            encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
            data_url = "data:image/png;base64," + encoded
            payload["input_references"] = [{"type": "image_url", "image_url": {"url": data_url}}]
        SpendLedger(self.ledger_path).reserve(
            job["budget_id"], total_usd=job["total_usd"], attempt_usd=job["per_attempt_usd"],
            max_attempts=job["max_attempts"])
        result = self._json(client, "POST", "/images", key=key, payload=payload)
        images = result.get("data", [])
        if len(images) != 1 or not isinstance(images[0].get("b64_json"), str):
            raise ValueError("OpenRouter did not return exactly one image")
        try:
            value = base64.b64decode(images[0]["b64_json"], validate=True)
        except ValueError as exc:
            raise ValueError("OpenRouter returned invalid image encoding") from exc
        actual = result.get("usage", {}).get("cost")
        if actual is not None and money(actual) > money(job["per_attempt_usd"]):
            raise ValueError("Reported cost exceeded the cap; stop and inspect provider billing")
        generation = {"model": model, "provider": endpoint["provider_tag"],
                      "prompt": prompt,
                      "prompt_version": TEXT_PROMPT_VERSION if text_only else PROMPT_VERSION,
                      "input_mode": "text" if text_only else "reference",
                      "quoted_usd": str(Decimal(quote) / 1_000_000), "reported_usd": actual,
                      "budget_id": job["budget_id"],
                      "source_sha256": reference["sha256"] if reference else None,
                      "reference_notes": reference_notes,
                      "transport_sha256": transport_hash,
                      "capabilities_checked_at": datetime.now(UTC).isoformat()}
        return self.catalog.add_candidate(name, value, generation=generation)
