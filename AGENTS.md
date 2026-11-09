# Codex instructions — BackyardBirds

You are implementing a reliable, maintainable Python application that produces a personal scientific bird field guide for a family. **Read this file first**, then the linked project docs.

## Product invariants

- TRMNL OG target: **800 × 480**, black pixels on white, PNG mode `1` at final output; no text smaller than needed for practical viewing. Favor readable typography over crowded mocks. **This legacy output must remain backward-compatible and independently deployable without Seeed hardware.**
- Owner-approved next milestone M5.5: **E1003 1872 × 1404, 16-level grayscale** implements high-resolution versions of the three OG dashboards. **E1004 1200 × 1600, six-color portrait** is a separate art-only natural-history plate with bird information at the bottom. Use full-resolution masters. M6A ships OG first; M6B adds optional adapters; M7 requires one local Docker admin UI with independently configurable dashboard/art modes. See `docs/MULTI_DISPLAY.md`.
- Backyard, Activity and Field Guide are dashboard layouts for **OG and E1003**, each with a real contextual QR. E1004 does not inherit dashboard chrome or the three-screen/QR requirement.
- E1004 uses original, scientifically accurate art inspired by the aesthetic/composition of John James Audubon's *Birds of America*, never the original plates or traced/recolored copies. Rotate unique species from the rolling last 24 hours, prioritize historically Rare species within that window, and use 20-minute rotation by default or 15 minutes configured. Caption text is deterministic and artwork remains separately cached/reviewed; do not generate art on every rotation.
- Draw text, charts, QR codes, and layout **deterministically in Python**, not in an image model.
- A species illustration is separate from the dashboard and keyed by **scientific name**.
- Dashboard artwork defaults to locally cached, approved illustrations; otherwise a licensed BirdNET-Go photograph (processed for 1-bit) or clearly labeled placeholder. E1004 uses its separate scientific art masters and a dated last-good plate when its eligible art queue is unavailable.
- Store cached original and derivative images, generation metadata, approval status, and state on a persistent Unraid volume.
- BirdNET-Go **read-only API** is the historical source of truth. Existing MQTT/HA discovery is optional for near-real-time event cues only.
- A BirdNET detection is a model-classified **sound event**, not a distinct bird count or sighting.

## Current infrastructure (do not modify)

- BirdNET-Go: `http://192.168.1.249:8180`, version **20261031**, built 2026-10-31T07:34:52Z.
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
- Never auto-publish generated scientific art before human review; image models can invent identifying plumage/anatomy.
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

## First assigned task

Implement only [docs/CODEX_FIRST_TASK.md](docs/CODEX_FIRST_TASK.md) unless the user explicitly changes scope.
