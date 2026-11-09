# Milestone roadmap

| Milestone | Scope | Acceptance gate |
| --- | --- | --- |
| M0 Foundation | This repo, Codex instructions, sample fixture, CI scaffold | Docs readable, lint + smoke tests run |
| M1 Offline Backyard renderer | Deterministic Pillow rendering and native 800x480 1-bit PNG, real QR, tests | Human approves preview at native size |
| M2 Remaining layouts | Activity heatmap and Field Guide, shared header/QR components | All 3 previews, QR scan, no clipped text |
| M3 Read-only BirdNET-Go | Version 20261031 API validation, adapter, normalization, cache | Compare 24h totals and recent detections against app |
| M4 Selection engine | Recent/rare/first-ever, confidence thresholds, daylight saving handling | Edge-case tests for false discoveries and stale data |
| M5 Illustration studio | BirdNET-Go reference images → opt-in OpenRouter line art; licensing, manual review, catalog; larger latest-bird Backyard portrait | One owner-approved Northern Flicker illustration, fallback and latest-event identity |
| M5.5 Multi-display offline rendering | Preserve OG 800x480 1-bit, add native E1003 1872x1404 16-gray and E1004 1600x1200 six-color profiles; reviewed color art optional, not automatic | All three layouts render in all three profiles; native PNG/mode/palette, decoded QR, visual readability and regression tests; no device required |
| M6A TRMNL OG + learn/listen QR (Christmas minimum) | Verify OG publishing, private-plugin/playlist behavior and refresh; Backyard QR learns/listens to featured bird, other QR targets stay contextual | Working OG hardware, species/audio correct, phone QR opens, last-good fallback; independent of Seeed availability |
| M6B Seeed transport adapters (optional hardware) | E1003 and E1004 firmware/ESPHome delivery trials, color/gray pipeline checks, per-device playlist/refresh and failure isolation | On-device image/color/QR/readability/latency tests; missing Seeed hardware does not delay OG |
| M7 Unraid multi-device deployment + admin UI | One Docker app, persistent device registry and secrets, LAN-only settings/preview/health screen, independent publish/last-good/backup | Configure and monitor one, two or all three displays; fault-isolated recovery; reboot/security/rollback tests |
| M8 Christmas finish | Print/mount enclosure or fridge bracket only for devices available; power, kitchen and office readability | Stable, delightful family-ready gift even when only the spare OG is available |

Rule: each milestone should be a small reviewable PR; split further if necessary. No skipping directly to Unraid deployment. See [multi-display design and Docker admin UI requirements](MULTI_DISPLAY.md). The existing TRMNL OG is a non-negotiable fallback; the E1003/E1004 must be optional, independently configurable additions.

### Current review state

M1 through M4 are merged. M5 illustration studio and the expanded latest-bird Backyard are ready
for feature-PR review. The owner accepted the revised Northern Flicker artwork/layout, requesting
only a smaller last-heard time, which was applied. Other generated candidates remain unapproved
until separately reviewed. Physical-display acceptance remains necessary; M5.5/M6/M7 multi-device requirements are planned only and have not been implemented. M6 has not started.

### Screen-specific QR destinations (owner request)

- **Backyard:** a mobile-friendly page about the bird currently displayed, with natural-history
  information and playable species audio. A suitable authoritative species page may supply this;
  a companion page can also link to that bird's backyard recording where available. Resolve by
  scientific name and test that the audio belongs to the displayed bird. Do not upload home audio
  to external providers. Include attribution/licensing and a useful unavailable-audio state.
- **Activity:** BirdNET-Go's activity page.
- **Field Guide:** BirdNET-Go details for the study bird, with the dashboard as an empty-state fallback.

Implement and verify this split in M6A alongside the TRMNL physical QR checks, then verify on other devices in M6B. The existing M4 routes
remain in place during M5; artwork generation does not change QR destinations.

### Current action

Complete the bounded M5 implementation and the owner's Northern Flicker artwork review, then implement M5.5 native multi-display rendering. Keep the spare OG functional without Seeed hardware. Do not
promote an unapproved candidate or start M6 delivery. The original M1 assignment remains in
[CODEX_FIRST_TASK.md](CODEX_FIRST_TASK.md) as historical setup guidance.
