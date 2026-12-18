# Our Backyard Birds

**Current work:** run the working OG from a persistent Unraid container with a local
admin UI. See the [M7 deployment guide](docs/M7_OG.md),
[Terminus delivery behavior](docs/M6A5_TERMINUS.md) and [roadmap](docs/ROADMAP.md).

M6B Seeed native file handoff and pending hardware checks: [instructions](docs/M6B_DELIVERY.md).
Offline art library planning/prewarming: [commands, budget and review boundaries](docs/ART_LIBRARY.md).
E1003-only seasonal garden engravings: [plant choices, provenance and placement](docs/E1003_BOTANICALS.md).
Bird Activity continuation pages: [rendering and current playlist manifest](docs/ACTIVITY_PAGES.md).

A private, family-focused digital field guide to the birds heard around our home. Built for **BirdNET-Go on Unraid**, the **TRMNL OG 7.5-inch 800 × 480 black-and-white e-ink display**, and a future **OpenRouter-assisted scientific illustration catalog**.

This is a real software project with a simple development process: documentation first, offline rendering, BirdNET-Go integration, artwork curation, then controlled deployment.

**Device roles (offline rendering available; hardware delivery planned):** TRMNL OG remains the default dashboard and guaranteed fallback. E1003 adds high-resolution grayscale versions of the same three dashboards. E1004 becomes a separate six-color **portrait bird-art display**, with bottom captions and a rare-priority rotation of unique species from the last 24 hours every 15 or 20 minutes. Its original, scientifically accurate plates take aesthetic/compositional direction from John James Audubon's *Birds of America* without using the original art. The [multi-display roadmap](docs/MULTI_DISPLAY.md) also covers independent adapters and one local Docker admin page.

## Product

M5.5 now provides offline native E1003 dashboards and an E1004 portrait art renderer with a
testable rare-first rotation selector. See [commands, review gates and limitations](docs/M5_5_RENDERING.md).
The existing OG renderer stays the default; hardware delivery remains M6.

The E1004 [color-art study](docs/SPECTRA_COLOR.md) adds an original hand-colored botanical
Sparrow candidate, actual six-color dithering comparisons, native 4bpp BMP export and an offline
review page. It preserves white paper and uses a small species/date inscription. Candidate
approval and physical calibration remain separate gates; E1003/OG dashboards are unchanged.

Three rotating dashboard screens for OG and E1003, each retaining a contextual QR code:

1. **The Backyard:** the latest bird heard, a large species illustration, last-heard time,
   concise field notes, recent detections, QR and a personal house study. Its former activity
   chart was removed in M5 to make room for the bird.
2. **Bird Activity:** per-species hourly heatmap and counts; no misleading midnight resets for a rolling 24-hour chart.
3. **Field Guide / Rare Finds:** collection-style species catalog, discovery history, photographs or approved scientific illustrations, and uncommon backyard sightings.

The Backyard portrait follows the latest recorded event. Discovery eligibility and local rarity
remain separate history classifications; they do not replace the latest bird on this screen.
This is an **acoustic observation log**, not a count of individual birds or confirmed physical visits.

## Architecture at a glance

```text
BirdNET-Go (existing Unraid container; read-only HTTP API)
    |
    v
BackyardBirds companion (Python; collector + persistent cache + renderer)
    |                              |
    |                              +--> optional OpenRouter illustration job
    |                                   (generate ONCE per species; human approval)
    v
800 x 480 black-and-white images --> TRMNL private plugin --> kitchen e-ink
    |
    +--> contextual QR code --> BirdNET-Go detection/details on home Wi-Fi

Existing MQTT -> Home Assistant integration remains untouched;
MQTT may later be used as an optional event/wakeup signal, not historical truth.
```

## Developer quick start

Requirements: Python 3.12+, Git, VS Code/Codex.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
ruff check .
pytest -q
python -m backyard_birds
python -m backyard_birds render --screen backyard --fixture fixtures/sample_day.json --output output/backyard.png
python -m backyard_birds render --screen activity --fixture fixtures/sample_collection.json --output output/activity.png
python -m backyard_birds render --screen field_guide --fixture fixtures/sample_collection.json --output output/field-guide.png
```

**M4 adds history-based feature selection, uncommon-at-home classification, and reviewed discovery
highlights to M3's read-only API and cache.** The first history import seeds a baseline without
announcing existing species as new. New candidates need repeated high-confidence evidence and
local approval; screens say **New in this record**, without claiming a lifetime backyard first.
`render --fixture` remains entirely offline, as does `render --data-dir` from an existing cache.
`sync` reads BirdNET-Go and renders three local PNGs without publishing to TRMNL.
The separate `publish-og` command validates delivery offline by default; only `--execute`
with an enabled local configuration uploads to the hosted TRMNL Webhook Image plugin.

```bash
python -m backyard_birds sync --base-url http://192.168.1.249:8180 --data-dir data --output-dir output/live
python -m backyard_birds render --base-url http://192.168.1.249:8180 --data-dir data --screen activity --output output/cached-activity.png
```

See [M4 selection rules](docs/M4_SELECTION.md) for thresholds, approval, expiry, history continuity,
and the persistent catalog. See [M3 integration and validation](docs/M3_BIRDNET.md) for API/time
semantics, configuration,
cache/failure behavior, and live acceptance results. See [M2 layouts](docs/M2_LAYOUTS.md) and
[M1 renderer notes](docs/M1_RENDERER.md) for the original fixtures and previews. All existing
fixture commands remain supported. Read [AGENTS.md](AGENTS.md) before later milestones.

## Security and operations

**M5 illustration studio:** cache BirdNET-Go's existing image and attribution by scientific name,
run an explicitly enabled, budgeted OpenRouter job, review the candidate, then reuse approved
local artwork. [Illustration workflow and commands](docs/ILLUSTRATIONS.md) cover provenance,
spend reservations, native previews and fallback behavior. Normal rendering never generates art.
Backyard's **Learn & Listen** QR opens the latest displayed bird's latest BirdNET-Go detection.
Activity opens BirdNET's dashboard; Field Guide opens its selected study bird's detection.

The owner's direct-generation workflow can ensure missing artwork before a fresh live render:
add `--generate-missing-art --illustration-job config/illustration_text_job.example.json` to
`sync`, with a locally configured key and an explicit shared budget ledger where applicable.
It uses the latest scientific name without a photo, caches the engraving, and reuses it without
further calls. Generated display is distinct from human approval. Missing/failed artwork uses a
readable text layout, never a pending label or generic substitute bird. See the illustration
workflow for caps, provenance and commands. Offline rendering never spends money.

The selected model is now GPT Image 2.6 Sunburst. The accepted White-throated Sparrow ships
with its full original and native derivative, so it no longer depends on a trial cache. The
text-job example selects Sunburst but leaves new-generation authorization disabled; additional
paid jobs require an approved allocation in the existing shared ledger. PR handoffs freshly
fetch BirdNET data once and freshly render all seven outputs: three OG dashboards, three
E1003 dashboards and the actual six-color E1004 art plate. Show all seven in the PR and user
handoff, with native PNG links and explicit candidate/fixture labels; never reuse stale review PNGs.

Illustration conversion defaults to `--ink-style floyd-steinberg` for finer grayscale detail;
`--ink-style threshold` remains available for comparison. Both render from full originals when present;
text and QR pixels remain crisp. See [ink and model quality](docs/INK_AND_MODEL_QUALITY.md) for
native comparisons and the separately authorized, one-attempt Sunburst experiment.

The Field Guide is a species register with **First recorded** and **Last heard** dates, plus an
independent daily species study. It includes all available species records, not just rarities or
confirmed first discoveries. All screen clocks use AM/PM. See [reader-language and species-note
sources](docs/SPECIES_ACCOUNTS.md) for the current presentation and its scientific references.

- The GitHub repository is private; **no credentials, authenticated URLs, secrets, recordings, or live data dumps belong in Git**.
- Runtime secrets and state live in Unraid appdata (outside the container image and repo).
- BirdNET-Go and Home Assistant must not be reconfigured by this project.
- Default to simulated data until the offline renderer and tests are accepted.
- `.env.example` is a template. Export variables in your shell; the CLI does not load `.env` files.
- All display images are produced programmatically (not by asking an image model to generate dashboard text or QR codes).
- The TRMNL e-ink is the presentation surface; the BirdNET-Go web UI remains the interactive drill-down destination.

## Project documents

- [Architecture](docs/ARCHITECTURE.md)
- [Integration inventory](docs/INTEGRATIONS.md)
- [Visual design](docs/DESIGN.md)
- [OpenRouter illustration workflow](docs/ILLUSTRATIONS.md)
- [Roadmap](docs/ROADMAP.md)
- [Multi-display renderer and device management plan](docs/MULTI_DISPLAY.md)
- [Codex's first task](docs/CODEX_FIRST_TASK.md)
- [Acceptance / testing](docs/ACCEPTANCE.md)
- [Git basics](docs/GIT_WORKFLOW.md)
- [Operational safety](docs/OPERATIONS.md)

Created as a Christmas gift for Brittany. Keep it delightful, factual, and dependable.

## Optional browser displays

The independent [browser bird display service](docs/BROWSER_DISPLAYS.md) provides lightweight landscape/portrait observation pages for Kiosk Satellite and Fully, native HA alert orchestration and per-display reveal gates. Deploy with the separate compose file; the e-ink gift service and Terminus are unaffected.
