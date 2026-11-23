# Codex instructions — BackyardBirds

You are implementing a reliable, maintainable Python application that produces a personal scientific bird field guide for a family. **Read this file first**, then the linked project docs.

## Active owner priority — November 10

The assembled Seeed TRMNL 7.5-inch OG DIY Kit is working with Terminus on Unraid, and the
owner has resumed M6A.5 app integration. Preserve that server and firmware. The owner confirmed
the first live Backyard page on the physical screen; continue recording reliability evidence
without treating that first frame as acceptance of every page or failure scenario. Follow
M6A.1–M6A.5 in docs/ROADMAP.md; earlier cloud-first sequencing is superseded.

## Product invariants

- Owner resumed M6A.5 on November 10: integrate the working OG through existing Terminus at
  `http://192.168.1.249:2300`. Prioritize Latest Bird Heard on newer observations; in quiet
  time rotate all Activity pages and Field Guide. Preserve the working server/firmware;
  use app-owned reversible handoff and do not claim physical acceptance without evidence.

- TRMNL OG target: **800 × 480**, black pixels on white, PNG mode `1` at final output; no text smaller than needed for practical viewing. Favor readable typography over crowded mocks. **This legacy output must remain backward-compatible and independently deployable without Seeed hardware.**
- Owner-approved next milestone M5.5: **E1003 1872 × 1404, 16-level grayscale** implements high-resolution versions of the three OG dashboards. **E1004 1200 × 1600, six-color portrait** is a separate art-only natural-history plate with bird information at the bottom. Use full-resolution masters. M6A ships OG first; M6B adds optional adapters; M7 requires one local Docker admin UI with independently configurable dashboard/art modes. See `docs/MULTI_DISPLAY.md`.
- Backyard, Activity and Field Guide are dashboard layouts for **OG and E1003**, each with a real contextual QR. E1004 does not inherit dashboard chrome or the three-screen/QR requirement.
- Activity shows all observed species, six rows per page, with continued headings and page/range labels. Include every current continuation in fresh OG/E1003 rendering and QR checks alongside the seven base layouts. Consumers use the current manifest's playlist, never old files found by directory globbing.
- Do not add decorative flora to Backyard / Latest Bird Heard. Seasonal plant studies belong only on E1003 Activity and Field Guide, one named plant per screen, in its seasonal state.
- E1004 uses original, scientifically accurate art inspired by the aesthetic/composition of John James Audubon's *Birds of America*, never the original plates or traced/recolored copies. Rotate unique species from the rolling last 24 hours, prioritize historically Rare species within that window, and use 20-minute rotation by default or 15 minutes configured. Caption text is deterministic and artwork remains separately cached/reviewed; do not generate art on every rotation.
- Draw text, charts, QR codes, and layout **deterministically in Python**, not in an image model.
- A species illustration is separate from the dashboard and keyed by **scientific name**.
- Dashboard artwork defaults to locally cached, approved illustrations. The owner's explicitly enabled `sync --generate-missing-art` path may instead generate, cache and immediately display a full-body text-only engraving without claiming scientific approval; rejected generated artwork must not be shown. When no usable art exists, use a readable text-only composition rather than a generic substitute bird or “Illustration pending.” E1004 uses its separate scientific art masters and a dated last-good plate when its eligible art queue is unavailable.
- E1004 art direction (November 9 refinement): original hand-colored copperplate/watercolor bird-and-botanical compositions on pure white paper. Substantial accurate plumage and seasonal vegetation color; no isolated monochrome twig study as accepted final art. Only restrained common/scientific names and an observation-date inscription appear below; no divider, paragraphs, timestamps, Rare badge or preview/debug labels in the plate. Rarity remains in queue priority. Candidate status stays in review metadata/UI. See `docs/SPECTRA_COLOR.md` for actual palette codes and offline comparisons; do not assume TRMNL firmware provides E1004 color.
- Store cached original and derivative images, generation metadata, approval status, and state on a persistent Unraid volume.
- BirdNET-Go **read-only API** is the historical source of truth. Existing MQTT/HA discovery is optional for near-real-time event cues only.
- A BirdNET detection is a model-classified **sound event**, not a distinct bird count or sighting.

## Current infrastructure (do not modify)

- BirdNET-Go: `http://192.168.1.249:8180`, version **20261122**, built 2026-11-22T14:32:02Z; owner patch verified read-only November 23. Accept compatible date releases from the 20261031 v2 baseline while validating response contracts.
- Existing MQTT broker: `192.168.1.197:1883`, base topic `birdnet`, Home Assistant discovery already enabled.
- Keep all integrations optional/configurable. Never require connection to home LAN for offline tests.

## Architecture conventions

- Python 3.12+, type hints, small modules, straightforward functions, Pillow for raster graphics, qrcode for QR encoding, pytest for tests, Ruff for lint.
- Separate data acquisition/normalization, classification/selection, illustration catalog, layout, delivery and persistence. Avoid an all-in-one script.
- Time-aware `America/New_York` aggregation; the rolling 24h window must work across midnight and DST transitions.
- Discovery eligibility needs configurable confidence and repeated confirmation, careful first-ever semantics, and deduplication.
- Uncommon/rare is **relative to our backyard history** unless explicitly grounded in a separate ecological dataset; do not equate rare-at-home with conservation rarity.
- Graceful degradation: stale timestamp, last-known-good image, fallback artwork, bounded retries, health status.
- No unnecessary notifications, no automatic changes to BirdNET-Go, MQTT broker, Home Assistant or TRMNL account settings.

## Safety, privacy, and costs

- NEVER commit `.env`, API tokens, MQTT passwords, private webhook URLs, phone-specific personal URLs, raw recordings, or real production detection dumps.
- Never upload user data or source photos to AI providers without an explicitly enabled generation job; validate licensing and retain attribution.
- OpenRouter is a **one-time, opt-in asset generation pipeline**, not a dependency for display refresh. Set per-attempt and total cost/retry caps.
- Preserve human review separately from generated display. The owner's November 8 request permits
  immediate display through `sync --generate-missing-art` with explicit budget/model configuration.
  Such artwork remains generated/unreviewed in metadata; never mark it human-approved automatically.
  Ordinary offline render commands do not generate images or spend funds.
- Images in `assets/reference/` are conceptual mockups, not accepted factual data or functioning QR codes.

## Git workflow

- Do not push directly to `main` or auto-merge PRs during feature development.
- One bounded task per `feat/... ` branch and one PR. Keep changes focused, explain tradeoffs and tests.
- Use descriptive commits. Prefer squash merge after review, no force pushing or rebasing needed for this project.
- If working in an environment without internet/LAN access, use fixtures/mocks. Don't work around this by exposing private services.

## Mandatory completion checks for each task

1. `ruff check .`
2. `pytest -q`
3. Screen output: OG exactly 800 × 480 mode `1`; M5.5+ also checks native E1003 dashboards and the E1004 1200 × 1600 portrait art plate's palette, caption and scientific accuracy. Decode dashboard QR codes; visually inspect every supported layout/profile at native size. E1004's art-only layout does not require a QR.
4. Tests must cover at least normal, empty/error, and an edge case relevant to the change.
5. PR summary with files changed, how to reproduce, screenshot/preview if visual, and remaining risks.
6. Every PR handoff must show **all seven freshly rendered outputs**, even for a one-page
   or documentation change: OG Backyard, Activity and Field Guide (800×480 mode `1`);
   E1003 Backyard, Activity and Field Guide (1872×1404, sixteen-gray); and the E1004 portrait
   art plate (1200×1600, actual six-color indexed output, not only its RGB master).
   Include all seven in the PR description and the user-facing handoff, with labeled native
   images or a labeled seven-panel contact sheet plus links to each native PNG. Fetch current
   BirdNET-Go data once and rerender every profile from that same captured snapshot; record
   its timestamp and each output's profile/artwork status. Never reuse an earlier PNG or
   present stale cached data as the review result. If live acquisition fails, report that
   failure and label any optional fixture preview explicitly. If an eligible approved E1004
   master is unavailable, use only an explicitly selected, identity/hash-checked color candidate
   for review and label it outside the art as unapproved; never activate it or imply it is approved.
   If seven valid renders cannot be produced, report the rendering check as incomplete and
   explain the missing output rather than silently omitting it. Offline tests may use fixtures.
   Verify dimensions/modes/palettes for all seven and decode all six dashboard QR codes.
   Cached original artwork may be reused without generation; cached review PNGs may not.
   For artwork comparisons, identify the selected catalog
   image and conversion profile; never silently substitute an older cached illustration
   for a newer comparison candidate or imply that an unselected candidate is active.

## Selected illustration style

The owner selected GPT Image 2.6 Sunburst as the engraving model. Reuse accepted Sunburst
originals; do not silently fall back to older Sparrow artwork or another generation model.
The accepted White-throated Sparrow is bundled with its original, native derivative and
provenance. New paid jobs still require explicit budget authorization and the shared ledger;
choosing a model does not increase the existing budget.
Floyd–Steinberg is the default for render, sync and illustration preview. Hero engravings
trim surrounding white paper and fit the complete animal inside 386×340 with an 8px margin.
Do not silently revert to threshold or shrink the bird by fitting the full blank square.

## Live preview workflow (owner authorization, November 9)

The owner raised the existing shared Sunburst studio cap to **$30** on November 9 for the
initial engraving and E1004 color library, retaining **$0.25 per attempt**, the existing ledger,
one attempt per missing-species/model/prompt signature and no automatic paid retries. Color
candidates remain separate and unapproved until human review; prewarming cannot activate them.
The 51 source register labels include Siren and Common True Katydid, which are excluded from
bird-art generation, leaving 49 bird labels and 98 profile-specific variants. For live previews,
always ensure missing engravings before rendering: use `sync --generate-missing-art` with the
locally enabled Sunburst job, API-key file and **the existing shared budget ledger**. A plain
sync that silently shows text-only content for a missing species does not fulfill this request.
Reuse already generated assets without another charge; generated display remains separate from
human approval. Never reset the ledger or exceed this cap. Report generation/budget failures.

This workspace has an ignored helper `../refresh_live.py` and enabled job
`../live-sunburst-job.json` (relative to this checkout), using `../pr10-live-data` as the canonical
cache and `../m5-data/illustrations/spend.sqlite3` as the shared ledger. The helper checks fresh
data and artwork preparation status so missing-art failure cannot be mistaken for success.

## First assigned task

Implement only [docs/CODEX_FIRST_TASK.md](docs/CODEX_FIRST_TASK.md) unless the user explicitly changes scope.
