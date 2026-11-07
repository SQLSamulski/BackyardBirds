# Codex task M1 — offline Backyard renderer

## Instructions

Read `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/DESIGN.md`, `docs/ACCEPTANCE.md` and `fixtures/sample_day.json` before editing.

Create a new branch `feat/m1-offline-backyard-renderer` from `main`. **Do not merge your own PR.**

## Build

Implement a small offline Python CLI (example `python -m backyard_birds render --screen backyard --fixture fixtures/sample_day.json --output output/backyard.png`) that renders a **real** 800x480 mode-`1` PNG using Pillow.

Include:

1. Our project title and reserved space for custom house header drawing.
2. A Northern Flicker featured bird, scientific name `Colaptes auratus`, concise fact and visual fallback (the actual final illustration is a separate asset milestone).
3. Three recently heard detections.
4. One backyard rare find.
5. Accurate 24-bin activity display using synthetic fixture counts.
6. Clearly legible `Know More` QR with a real encoded URL from the fixture.
7. Visible last-updated / sample-data label to avoid confusing demo numbers with live detections.

Preserve whitespace. Prioritize legibility over exact reproduction of historical high-resolution mockups. No browser/JS app. Avoid network activity.

## Tests

- Dimensions 800x480 and Pillow mode `1`, valid PNG encoding.
- QR payload check (or test independent QR-generation helper), adequate quiet-zone sizing.
- Synthetic fixture is read without any live API call.
- Missing illustration produces a deliberate fallback.
- Empty recent detections still renders.
- Long species names and day/date text do not overflow.
- Include screenshot/PNG artifact and run `ruff check .`, `pytest -q`.

## Non-goals (strict)

No BirdNET-Go API calls, MQTT connection, HA sensors, OpenRouter, TRMNL webhook, Unraid/Docker publishing, live secrets, new first-ever logic, full three-screen rollout.

## Deliverables

One small PR with executable local instructions, screenshot or render artifact, tests executed, caveats, and exact file list. Let the product owner review the rendered screen **before** moving on to M2.
