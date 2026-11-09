# Milestone roadmap

| Milestone | Scope | Acceptance gate |
| --- | --- | --- |
| M0 Foundation | This repo, Codex instructions, sample fixture, CI scaffold | Docs readable, lint + smoke tests run |
| M1 Offline Backyard renderer | Deterministic Pillow rendering and native 800x480 1-bit PNG, real QR, tests | Human approves preview at native size |
| M2 Remaining layouts | Activity heatmap and Field Guide, shared header/QR components | All 3 previews, QR scan, no clipped text |
| M3 Read-only BirdNET-Go | Version 20261031 API validation, adapter, normalization, cache | Compare 24h totals and recent detections against app |
| M4 Selection engine | Recent/rare/first-ever, confidence thresholds, daylight saving handling | Edge-case tests for false discoveries and stale data |
| M5 Illustration studio | BirdNET-Go reference images → opt-in OpenRouter line art; licensing, manual review, catalog; larger latest-bird Backyard portrait | One owner-approved Northern Flicker illustration, fallback and latest-event identity |
| M6 TRMNL + learn/listen QR | Private plugins, image upload, rotation; Backyard QR opens the displayed bird's learn/listen page; Activity and Field Guide QR open BirdNET-Go | Device updates; each QR opens its intended page; phone can play the displayed species' audio |
| M7 Unraid deployment/hardening | Persistent volumes, health, logs, restart, backup, rollback | Reboot/failure tests |
| M8 Christmas finish | 3D-printed enclosure, power, kitchen readability | Stable, delightful family-ready gift |

Rule: each milestone should be a small reviewable PR; split further if necessary. No skipping directly to Unraid deployment.

### Current review state

M1 through M4 are merged. M5 illustration studio and the expanded latest-bird Backyard are ready
for feature-PR review. The owner accepted the revised Northern Flicker artwork/layout and
the full-body Sunburst White-throated Sparrow. Latest bird heard now uses the larger subject
fit and defaults to Floyd–Steinberg. Other generated candidates remain unapproved
until separately reviewed. Physical-display acceptance remains necessary; M6 has not started.

### Screen-specific QR destinations (owner request)

- **Backyard:** a mobile-friendly page about the bird currently displayed, with natural-history
  information and playable species audio. A suitable authoritative species page may supply this;
  a companion page can also link to that bird's backyard recording where available. Resolve by
  scientific name and test that the audio belongs to the displayed bird. Do not upload home audio
  to external providers. Include attribution/licensing and a useful unavailable-audio state.
- **Activity:** BirdNET-Go's main `/ui/dashboard` page with its activity chart.
- **Field Guide:** BirdNET-Go details for the study bird, with the dashboard as an empty-state fallback.

Implement and verify this split in M6 alongside the physical QR checks. The existing M4 routes
remain in place during M5; artwork generation does not change QR destinations.

### Current action

Include the owner's shared pixel-font refinement in M5: retain field-guide serif headings,
use native-size TRMNL body/metadata fonts on all three pages, and review Latest bird heard
first before further layout work. This does not start M6 publishing.

Complete the bounded M5 implementation and the owner's Northern Flicker artwork review. Do not
promote an unapproved candidate or start M6 delivery. The original M1 assignment remains in
[CODEX_FIRST_TASK.md](CODEX_FIRST_TASK.md) as historical setup guidance.
