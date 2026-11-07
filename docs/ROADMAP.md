# Milestone roadmap

| Milestone | Scope | Acceptance gate |
| --- | --- | --- |
| M0 Foundation | This repo, Codex instructions, sample fixture, CI scaffold | Docs readable, lint + smoke tests run |
| M1 Offline Backyard renderer | Deterministic Pillow rendering and native 800x480 1-bit PNG, real QR, tests | Human approves preview at native size |
| M2 Remaining layouts | Activity heatmap and Field Guide, shared header/QR components | All 3 previews, QR scan, no clipped text |
| M3 Read-only BirdNET-Go | Version 20261031 API validation, adapter, normalization, cache | Compare 24h totals and recent detections against app |
| M4 Selection engine | Recent/rare/first-ever, confidence thresholds, daylight saving handling | Edge-case tests for false discoveries and stale data |
| M5 Illustration studio | OpenRouter opt-in generation, credit/licensing, manual review, catalog | One reviewed Northern Flicker illustration and fallback |
| M6 TRMNL integration | Private plugin(s), image upload, scheduled screen changes | Real device updates successfully, scans work |
| M7 Unraid deployment/hardening | Persistent volumes, health, logs, restart, backup, rollback | Reboot/failure tests |
| M8 Christmas finish | 3D-printed enclosure, power, kitchen readability | Stable, delightful family-ready gift |

Rule: each milestone should be a small reviewable PR; split further if necessary. No skipping directly to Unraid deployment.

### Current review state

M1 through M3 are merged. M4 adds selection and retained history in a separate feature PR against
main; [M4 selection rules and validation](M4_SELECTION.md) cover confidence, confirmation, local
approval, rarity, continuity, expiry and DST. The feature PR is not auto-merged. Physical-display
acceptance remains necessary. M5 artwork work has not started.

### First action

Implement only [CODEX_FIRST_TASK.md](CODEX_FIRST_TASK.md). Start offline, with Northern Flicker. Do not ask for or connect secrets yet.
