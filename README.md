# Brittany's Backyard Birds

A private, family-focused digital field guide to the birds heard around our home. Built for **BirdNET-Go on Unraid**, the **TRMNL OG 7.5-inch 800 × 480 black-and-white e-ink display**, and a future **OpenRouter-assisted scientific illustration catalog**.

This is a real software project with a simple development process: documentation first, offline rendering, BirdNET-Go integration, artwork curation, then controlled deployment.

## Product

Three rotating screens, each retaining a **Know More** QR code:

1. **The Backyard:** featured bird, a concise fact, recently heard, rare finds, rolling 24-hour activity, and a personal line drawing of our home.
2. **Bird Activity:** per-species hourly heatmap and counts; no misleading midnight resets for a rolling 24-hour chart.
3. **Field Guide / Rare Finds:** collection-style species catalog, discovery history, photographs or approved scientific illustrations, and uncommon backyard sightings.

A confirmed first-ever species may temporarily take over the featured panel. This is an **acoustic observation log**, not a count of individual birds or confirmed physical visits.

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

**M2 implements all three offline layouts.** The CLI reads synthetic fixtures and makes no network calls. See [M2 layouts and previews](docs/M2_LAYOUTS.md) for the Activity heatmap, Field Guide, fixture schema, and validation, and [M1 renderer notes](docs/M1_RENDERER.md) for the original Backyard screen. M1's original fixture remains supported. Read [AGENTS.md](AGENTS.md) before working on later milestones. Live BirdNET-Go integration begins in M3, after layout review.

## Security and operations

- The GitHub repository is private; **no credentials, authenticated URLs, secrets, recordings, or live data dumps belong in Git**.
- Runtime secrets and state live in Unraid appdata (outside the container image and repo).
- BirdNET-Go and Home Assistant must not be reconfigured by this project.
- Default to simulated data until the offline renderer and tests are accepted.
- `.env.example` is a template; use an ignored `.env` locally.
- All display images are produced programmatically (not by asking an image model to generate dashboard text or QR codes).
- The TRMNL e-ink is the presentation surface; the BirdNET-Go web UI remains the interactive drill-down destination.

## Project documents

- [Architecture](docs/ARCHITECTURE.md)
- [Integration inventory](docs/INTEGRATIONS.md)
- [Visual design](docs/DESIGN.md)
- [OpenRouter illustration workflow](docs/ILLUSTRATIONS.md)
- [Roadmap](docs/ROADMAP.md)
- [Codex's first task](docs/CODEX_FIRST_TASK.md)
- [Acceptance / testing](docs/ACCEPTANCE.md)
- [Git basics](docs/GIT_WORKFLOW.md)
- [Operational safety](docs/OPERATIONS.md)

Created as a Christmas gift for Brittany. Keep it delightful, factual, and dependable.
