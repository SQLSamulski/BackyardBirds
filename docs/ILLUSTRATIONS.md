# OpenRouter scientific illustration engine (future milestone)

## Pipeline

1. New scientific name detected; check local approved catalog.
2. If absent, immediately display a licensed original photo processed for monochrome (or placeholder). Never block dashboard refresh.
3. If operator explicitly enables generation, fetch the source photo and license/author metadata; reject sources without suitable modification rights.
4. Send **reference image + species name + versioned style prompt** to an image-capable OpenRouter model that supports reference-image input (verify API/model capabilities at implementation time).
5. Save unmodified source, generated original, metadata, and a downscaled 1-bit TRMNL derivative on a persistent volume.
6. Require human approval of key field marks/anatomy, source license, and visual match before promoting.
7. Cache approved asset permanently and reuse across all screens. Regeneration is a new candidate; never overwrite approved art until accepted.

## Style prompt v1 (for experimentation, not yet model-specific)

> Illustrate the bird in the provided reference photograph as a faithful scientific
> natural-history plate. Preserve species-specific silhouette, bill, head pattern,
> primary/secondary feather markings and proportions; do not invent extra toes,
> wings, markings or tail feathers. Traditional fine black ink engraving,
> controlled cross-hatching, elegant yet high-contrast at small size.
> Natural side or three-quarter pose on a minimal branch, pure white background,
> no labels, typography, border, logos or watermarks. One whole bird, fully visible.

Never rely on generated art as biological verification. Review mistakes manually.

## Metadata

Key by normalized binomial (scientific name). Store source URL/provider, license, credit/attribution, source hash, model identifier, prompt/version, generated timestamp, cost estimate, reviewer approval, asset file hashes, and fallback reason.

## Controls

- `ILLUSTRATION_GENERATION_ENABLED=false` initially.
- Explicit per-task budget and retry/timeout limits; no uncontrolled background spending.
- No secret values in repo or image metadata.
- No continuous image inference for e-ink updates.
