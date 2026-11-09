"""Explicitly enabled, cache-first text engraving before a fresh sync render."""

import json
from pathlib import Path

from backyard_birds.artwork import bundled_illustration
from backyard_birds.illustration_jobs import TEXT_PROMPT, OpenRouterStudio
from backyard_birds.illustrations import IllustrationCatalog, digest, species_key, write_json


def ensure_engraving(name: str, catalog: IllustrationCatalog, template: dict, *,
                     key: str | None = None, ledger_path: Path | None = None) -> str:
    """Caller explicitly authorizes immediate generated display; never claims human approval."""
    if bundled_illustration(name):
        return "cached"
    found = catalog.resolve(name)
    if found and found[1] in {"Reviewed illustration", "Generated engraving"}:
        return "cached"
    if template.get("pricing_mode") == "token_trial":
        raise ValueError("Premium trials are standalone experiments, not automatic refresh jobs")
    job = template | {"scientific_name": name, "input_mode": "text", "max_attempts": 1}
    # Stable per-species/style/model budget ID prevents a failed refresh becoming paid retries.
    parameters = ({"size": job["size"], "quality": job["quality"],
                   "pricing_mode": "token_budget"} if job.get("pricing_mode") == "token_budget"
                  else {"resolution": job["resolution"], "aspect_ratio": job["aspect_ratio"]})
    signature = digest(json.dumps({"prompt": TEXT_PROMPT.format(scientific_name=name),
                                   "model": job["model"], **parameters},
                                  sort_keys=True).encode())[:12]
    job["budget_id"] = f"text-cache-{species_key(name)[:40].replace('_', '-')}-{signature}"
    identifier = OpenRouterStudio(catalog, ledger_path=ledger_path).generate(
        job, enabled=True, key=key)
    # Separate from approved.json: generated art is displayed, but not falsely marked reviewed.
    write_json(catalog.directory(name) / "generated.json",
               {"id": identifier, "display_policy": "owner-enabled-immediate"})
    return "generated"
