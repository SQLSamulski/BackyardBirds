# OpenRouter scientific illustration engine — M5

## Current model and accepted artwork

The owner selected **GPT Image 2.6 Sunburst** after comparing native threshold and diffusion
renders. The accepted White-throated Sparrow is bundled with its full original and provenance
and selected in the live catalog; its two older Seedream candidates were removed locally.
The text-job example now uses Sunburst's `token_budget` mode, with a separate generation
authorization flag disabled until a new budget is approved. Cached art requires neither a key
nor a paid request. See [quality and budget details](INK_AND_MODEL_QUALITY.md). The historical
Seedream/reference experiments below describe how the pipeline evolved, not today's model choice.

## Owner's text-only trial — November 8, 2026

The owner requested bypassing the BirdNET-Go reference photograph and testing direct generation
from the scientific name using their prompt. This explicitly changes the earlier photo-first
generation direction below. Text-only jobs set `input_mode` to `text`; existing jobs without
this field retain their reference-image behavior. Use
`config/illustration_text_job.example.json` with the existing `illustrate generate` command.

The text-only prompt is:

> Create a lineart black and white image of Zonotrichia albicollis in the style of a field
> guide engraving optimized for an e-ink display optimized for a 386 x 340. The engraving
> instructions: black ink, white background, readable contours, controlled feather hatching,
> and no labels.

The owner subsequently required whole-animal framing. Prompt version
`owner-text-386x340-v2-full-body` appends explicit full-body side/three-quarter composition,
head/bill/feet/tail visibility, white margins, and prohibitions on close-ups, busts or cropped
body parts. Reference-mode prompts receive the same framing requirement and now target the
actual 386×340 slot. The renderer fits images proportionally without cropping. Model compliance
still needs visual inspection; a prompt requirement alone cannot prove anatomical completeness.

Only the scientific name is substituted for another species. No reference image is read,
downloaded or transmitted; the payload omits `input_references`. Metadata identifies a text
prompt source and hashes that prompt. It does not invent a photo source, attribution or license.
Original output and native-size derivatives are cached by scientific name. Reference-specific
correction notes/hashes are rejected in this mode. Model input/output capabilities, zero-reference
endpoint support, resolution/aspect ratio and flat pricing are checked before reserving budget.
The existing shared total/per-attempt ledger and no-automatic-paid-retry behavior still apply.

The real test used `bytedance-seed/seedream-4.5`, 2K, 1:1 and reported $0.04. The returned image
was a close-up head/upper-body portrait; the exact prompt does not specify whole-bird framing.
Its explicit page preview was fitted into 386×340 and rendered as an 800×480 mode-1 PNG with a
decoded contextual QR. It was not described as reference-matched or scientifically approved.

The owner then requested wiring missing-art generation into the actual live refresh. Use:

```bash
python -m backyard_birds sync --base-url http://birdnet-host:8180 --data-dir data --output-dir output/live --generate-missing-art --illustration-job config/illustration_text_job.example.json
```

Provide the API key through the environment or `--api-key-file`; use `--budget-ledger` when
continuing an existing shared budget. The template supplies model, size/quality and
budget caps. For Sunburst, explicitly authorize generation only after budget approval.
The actual latest bird's scientific name replaces its example species. The sync
uses a stable per-species/model/style budget ID and one paid attempt; repeated refreshes cannot
turn a failed attempt into automatic paid retries. A new style/model creates another job within
the same shared overall cap. No reference photo is retrieved or transmitted.

The opt-in refresh checks approved/bundled or generated cached artwork first. On a miss it runs
the bounded full-body text job before rendering, stores the original/derivatives and marks a
separate `generated.json` display pointer. The next refresh reuses that pointer without model
calls or charges. Rendering from the saved cache is completely offline.

Immediate generated display is explicitly owner-authorized, not human scientific approval.
Candidate status/review history and `approved.json` remain separate; automatic display never
creates an approval receipt. Rejecting a candidate disables its generated display. On failure,
missing credentials or exhausted budget, fresh counts still render with a deliberate text-only
main panel if no other usable artwork exists. There is no pending message or generic substitute
bird. `status.json` exposes artwork preparation as cached/generated/unavailable/local. Stale,
empty or failed-source snapshots never start generation. Ordinary sync without the opt-in flag
and all offline render commands make no model calls.

## Historical reference-photo pipeline

1. New scientific name detected; check local approved catalog.
2. If absent, display a cached licensed photo processed for monochrome or use the text-only panel.
3. Use the photo already associated with the BirdNET-Go scientific name. Retrieve its existing
   image and attribution through the read-only `/api/v2/media/species-image?name=...` and
   `/api/v2/media/species-image/info?name=...` endpoints. Preserve provider, author, license,
   retrieval URL and image hash. An MQTT image URL may identify the same source, but MQTT is
   optional event transport; scientific-name classification and historical selection still come
   from BirdNET-Go. Never classify the bird a second time from the reference photograph.
   Reject unknown modification rights. A separate public-domain photo is an explicit fallback,
   not the normal acquisition path.
4. Send **reference image + species name + versioned style prompt** to an image-capable OpenRouter model that supports reference-image input (verify API/model capabilities at implementation time).
5. Save unmodified source, generated original, metadata, and a downscaled 1-bit TRMNL derivative on a persistent volume.
6. For the historical reference workflow, require human approval before promoting to approved art.
   The explicit text-only immediate-display workflow above keeps generated status separate.
7. Cache approved asset permanently and reuse across all screens. Regeneration is a new candidate; never overwrite approved art until accepted.

The owner's product-chat reference confirms this source order: **BirdNET-Go image → OpenRouter
line art → human review → reusable local asset**. No changes to MQTT/Home Assistant are needed.
The first Flicker image was verified in the installed API: photographer Adam Jackson, provider
`avicommons`, license `CC0 1.0 Universal`, with the CC0 license URL retained. No audio or house
photograph is sent to the image provider.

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

## M5 commands

All artifacts live under `DATA_DIR/illustrations/<normalized_scientific_name>/`. Import the
existing BirdNET-Go reference and its license/credit first:

```bash
python -m backyard_birds illustrate birdnet-reference --scientific-name "Colaptes auratus" --base-url http://192.168.1.249:8180 --data-dir data
```

This uses the exact `name` query parameter used by the installed UI. The photo proxy and info
requests are read-only, bounded to 15 seconds each, and reject redirects, missing images,
unrecognized rights and absent attribution. The source provider is preserved; an unknown license
does not become permission merely because BirdNET-Go displays the image. Supported explicit
modification licenses are Public Domain, CC0 1.0, CC BY 4.0 and CC BY-SA 4.0. Other licenses need
an explicit adapter/review, rather than silently discarding their terms. A licensed local file can
also be imported with `illustrate reference --image ... --source-url ... --license ... --credit ...
--license-url ...`; this is a fallback/operator route.

Copy/edit `config/illustration_job.example.json` and provide an API key through the environment or
an ignored `.key` file. Never put a key in the job JSON or command arguments:

```bash
python -m backyard_birds illustrate generate --job config/illustration_job.example.json --data-dir data --enable-generation
python -m backyard_birds illustrate status --scientific-name "Colaptes auratus" --data-dir data
```

`--api-key-file` reads a local credential file without printing it. `ILLUSTRATION_GENERATION_ENABLED`
defaults false for standalone jobs; an explicit flag opts into a job. Offline render and ordinary
sync do not generate. Only the separate `sync --generate-missing-art` opt-in enables the
cache-miss preparation step described above.

The adapter uses OpenRouter's dedicated `/api/v1/images` API, with `input_references` only for
reference mode. Before each submission it reads live model/endpoint capabilities and prices,
requires the selected input modality and image output, validates resolution/aspect ratio, and
pins a flat-priced provider with
fallback routing disabled. Unknown token/megapixel/variant billing is rejected because M5 cannot
establish a conservative bound for it. Reference transport contains only the licensed image and
species/style prompt, never home audio, detection history, a house photo or source credentials.

The verified initial model is `bytedance-seed/seedream-4.5`, with a flat quoted $0.04/image at the
time of the trial. **Use 2K or 4K.** OpenRouter's discovery response advertised 1K, but the provider
requires at least 2K; M5 rejects 1K before networking or reserving funds. Sources:
[OpenRouter image API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation),
[live endpoint metadata](https://openrouter.ai/api/v1/images/models/bytedance-seed/seedream-4.5/endpoints),
[provider image parameters](https://docs.byteplus.com/en/docs/modelark/image-generation-api).
Capabilities and prices can change, so the adapter checks them rather than treating this trial
price as a permanent guarantee.

## Budget and failure behavior

The owner approved **$1 overall and $0.10 per attempt** for the first trial. An SQLite ledger
reserves the complete per-attempt cap *before* a paid POST. It enforces a shared overall cap
across job IDs, plus each job's 1–3 attempt limit; caps cannot silently increase after a restart.
An explicit correction can use a new job ID while sharing the same ledger and overall cap.
`--budget-ledger` preserves the same spend accounting when references/catalog locations change.
Ambiguous failures keep their reservation. There is no automatic paid retry or refund, and no
provider fallback that could create unbounded duplicate charges. These are application-side
reservations, not a replacement for provider-side key limits or a guarantee about external billing.

The source and generated originals are preserved byte-for-byte, with SHA-256 hashes and cached
186×137 mode-1 PNG derivatives. The expanded Backyard renders its **386×340** portrait directly
from that full-resolution original, preserving detail instead of enlarging a tiny 1-bit thumbnail.
Read-time integrity checks try approved/bundled or owner-enabled generated illustration, then
a licensed reference photograph. Missing/corrupt art uses the text-only panel. Offline lookup
never starts a generation job; the explicit live preparation step is separate. Reference mode
accepts a single PNG/JPEG/WebP raster under the byte/pixel limits and
caps API response size/time; SVG/animated payloads are rejected. Safe HTTP diagnostics omit
credentials and image data. The renderer does not make HTTP calls.

## Review and promotion

```bash
python -m backyard_birds illustrate preview --scientific-name "Colaptes auratus" --candidate CANDIDATE_ID --fixture fixtures/sample_day.json --data-dir data --output output/art-review.png
python -m backyard_birds illustrate review --scientific-name "Colaptes auratus" --candidate CANDIDATE_ID --decision approve --reviewer "Owner" --notes "Field marks, source rights and native appearance checked" --confirm-field-marks --confirm-license --confirm-native-preview --data-dir data
python -m backyard_birds render --fixture fixtures/sample_day.json --artwork-dir data/illustrations --output output/flicker.png
```

At the owner's request, the image preview has no embedded review tag. The command output and
catalog status explicitly retain its unapproved state; preview never changes the approved pointer.
Approval requires human review of identifying marks/anatomy, license and native appearance.
Reject with `--decision reject` and explanatory notes. A new candidate cannot replace an existing
approval until separately accepted. All reviews retain reviewer/notes/time. Reference-specific
correction notes require the exact source hash, so a correction for one sex/pose cannot silently
apply to a different reference. The initial candidate added a cheek mark absent from the source;
the owner requested a revision. The revision removed the solid cheek mark, and the owner then
requested a larger latest-bird layout. No unchecked candidate is described as scientifically approved.

The current Backyard gives the bird the main panel's full height, moves the divider to the right,
and places name/time/notes in the narrower column. Its activity chart is removed; Activity retains
the 24-hour chart. Live portrait identity, facts, artwork and QR all follow the latest non-false-
positive event by timestamp/ID, even if a different species is more common or an M4 feature suggestion.

Cached live rendering finds art under the supplied data directory. The owner-approved Northern
Flicker native plate and its provenance receipt also ship with the package for offline reuse.
Fixture rendering can use `--artwork-dir` to test another runtime catalog; its current pixel
reference intentionally includes the accepted larger layout and approved bundled Flicker.
Full reference/generated originals remain in the persistent runtime catalog for new sizes and
future review; the packaged display plate is not a substitute for backing up that catalog.
The Backyard currently has the illustration slot; the register and chart keep their existing
clear layouts and contextual QRs. Persist/back up the whole catalog and spend ledger for Unraid.

## Boundaries

Source metadata currently comes from BirdNET-Go's API, not a new MQTT subscription. MQTT/HA
remains untouched. Missing-image wakeups/automatic scheduling are later deployment work;
generation is always explicitly enabled. Human approval and immediate generated display are
separate metadata states; the owner's opt-in permits the latter. M5's reviewed-art
artwork acceptance gate is met by the owner's acceptance of the revised Flicker and enlarged
layout, with only the last-heard time reduced from 17px to 15px. Physical device readability remains
an M6 check. M6 also implements the requested Backyard learn/listen QR; other QRs remain BirdNET-Go.
