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

M1 and M2 are approved and merged. M3 adds the read-only adapter, normalization and local cache
in a separate feature PR; [M3 acceptance evidence](M3_BIRDNET.md) includes the installed-version
check, rolling totals, recent-event comparison and verified QR routes. Physical-display acceptance
remains necessary. M4 selection/discovery logic has not started.

### First action

Implement only [CODEX_FIRST_TASK.md](CODEX_FIRST_TASK.md). Start offline, with Northern Flicker. Do not ask for or connect secrets yet.
