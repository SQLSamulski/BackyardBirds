# Milestone roadmap

| Milestone | Scope | Acceptance gate |
| --- | --- | --- |
| M0 Foundation | This repo, Codex instructions, sample fixture, CI scaffold | Docs readable, lint + smoke tests run |
| M1 Offline Backyard renderer | Deterministic Pillow rendering and native 800x480 1-bit PNG, real QR, tests | Human approves preview at native size |
| M2 Remaining layouts | Activity heatmap and Field Guide, shared header/QR components | All 3 previews, QR scan, no clipped text |
| M3 Read-only BirdNET-Go | Version 20261031 API validation, adapter, normalization, cache | Compare 24h totals and recent detections against app |
| M4 Selection engine | Recent/rare/first-ever, confidence thresholds, daylight saving handling | Edge-case tests for false discoveries and stale data |
| M5 Illustration studio | BirdNET-Go reference images → opt-in OpenRouter line art; licensing, manual review, catalog; larger latest-bird Backyard portrait | One owner-approved Northern Flicker illustration, fallback and latest-event identity |
| M5.5 Dashboard profiles + portrait bird art | Preserve default OG 800x480 1-bit dashboard; add E1003 1872x1404 16-gray versions of the same three dashboard screens; E1004 becomes a separate 1200x1600 portrait, six-color natural-history art plate with bottom bird information | Three dashboard layouts on OG and E1003, plus the E1004 art plate; native format/palette, dashboard QR, scientific review, rare-priority rolling-24h unique-species queue and simulated 15/20-minute rotation; no device required |
| M6A TRMNL OG + learn/listen QR (Christmas minimum) | Verify OG publishing, private-plugin/playlist behavior and refresh; Backyard Learn & Listen QR opens the latest displayed detection, other QR targets stay contextual | Working OG hardware, species/audio correct, phone QR opens, last-good fallback; independent of Seeed availability |
| M6B Seeed transport adapters (optional hardware) | E1003 high-resolution dashboard delivery and E1004 portrait art delivery; verify orientation, six-color fidelity, independent refresh and failure isolation | On-device dashboard QR/readability and art/caption accuracy; E1004 15/20-minute rotation and busy-refresh checks; missing Seeed hardware does not delay OG |
| M7 Unraid multi-device deployment + admin UI | One Docker app, persistent device registry and secrets, LAN-only settings/preview/health; separate dashboard playlists and rare-priority portrait art rotation | Configure one, two or all three displays, including E1004 rolling-24h species queue and 15/20-minute cadence; fault-isolated publish/last-good/backup and reboot/security/rollback tests |
| M8 Christmas finish | Print/mount enclosure or fridge bracket only for devices available; power, kitchen and office readability | Stable, delightful family-ready gift even when only the spare OG is available |

Rule: each milestone should be a small reviewable PR; split further if necessary. No skipping directly to Unraid deployment. See [multi-display design and Docker admin UI requirements](MULTI_DISPLAY.md). The existing TRMNL OG is a non-negotiable fallback; the E1003/E1004 must be optional, independently configurable additions.

### Device roles and E1004 art direction (owner update, November 9)

- **TRMNL OG:** the default dashboard, retaining Backyard / Latest bird heard, Activity and
  Field Guide. It remains the guaranteed Christmas fallback.
- **E1003:** a native high-resolution grayscale version of those same three dashboard screens.
- **E1004:** a slow-refresh **portrait art piece**, not a dashboard. Use new scientifically
  accurate illustrations with the natural-history aesthetic and composition of John James
  Audubon's *Birds of America* as direction. Do not use, trace, crop, recolor or reproduce the
  original plates; anatomy, field marks, current taxonomy and plausible behavior take priority
  over historical styling. Use substantial hand-colored bird-and-seasonal-botanical art on white paper. Typeset only
  restrained common/scientific names and an observation-date inscription below; no divider,
  paragraphs, Rare badge or technical preview labels. Rich notes remain in metadata/details.

Rotate E1004 plates through **unique species detected in the rolling last 24 hours**. This is
the day's eligible acoustic record, not every repeated clip, individual birds or the entire
historical catalog. Prioritize eligible species marked **Rare** by our historical backyard
classification; an older rarity outside the 24-hour window is not eligible. Target one plate
every **20 minutes by default**, with **15 minutes** configurable. Reuse cached profile-specific
masters; rotation itself does not generate new art. Skip identical refreshes for a one-species
queue, and stop rotation on empty/stale data while retaining a truthfully dated last-good plate.
M5.5 tests selection/cadence offline; actual portrait mapping, refresh timing and delivery are M6B.

### Planned task: observation-triggered seasonal E1004 art (M7 runtime generation)

The November 9 color library is the **autumn/fall candidate set**. Retain those originals and
their separate review status. Do not pre-generate spring, summer and winter variants for the
whole historical catalog. This task is planned, not an enabled seasonal-generation service.

- When fresh, eligible rolling-24-hour detections include a bird without usable color art for
  the current local season, queue one background generation job for that species and season.
  A season change alone does not generate images for unobserved birds. Historical register
  membership does not trigger a job.
- Key persistent color variants by scientific name, local season, art-direction/prompt version
  and generation model. Reuse a valid matching master on later observations and rotations;
  keep the autumn set rather than replacing or deleting it. Do not generate on every refresh,
  rotation or year change when a matching seasonal master is already available.
- Keep scientifically accurate birds in original nineteenth-century hand-colored engraving
  compositions. Match accompanying plants to spring bloom/new growth, summer foliage/flowers,
  autumn foliage/fruit/seed structures, or winter evergreen/bare forms as appropriate to the
  plant and coastal Virginia. Do not infer a bird's age, sex or plumage from the date alone.
- Queue asynchronously while displays continue using eligible reviewed art or a truthfully
  dated last-good plate. Missing seasonal art must not block dashboard delivery or silently
  present an autumn composition as a newly generated winter plate. Review status remains
  separate; this request does not auto-approve or activate color candidates.
- Reuse the shared spend ledger, explicit remaining authorization, per-attempt cap, deduplication,
  bounded concurrency and no automatic paid retries. Never spend beyond the authorized cap or
  create a new ledger to bypass it. Retain generated results and provenance on persistent storage.

Acceptance: local season boundaries and replay dates; observed versus unobserved species;
repeated observations/rotation causing only one job; cache reuse across years; stale/empty data
and budget/provider failures; seasonal botanical review at native six-color resolution; and
unchanged OG/E1003 delivery. The M7 admin UI exposes pending jobs, season, review and budget
status. This is E1004 color artwork; it does not add flora to Backyard / Latest Bird Heard.

The supported layout matrix is now **3 OG dashboards + 3 E1003 dashboards + 1 E1004 art layout**,
not three dashboard screens on every device. The art plate has no dashboard stats, activity
chart, recently-heard panel or house/header rail. Dashboard QR requirements remain on OG/E1003;
an E1004 QR is not required by this art-only design.

### M5.5 implementation review

Offline native E1003 dashboards and the E1004 portrait art renderer/rotation are implemented
for review. OG output remains the default. The seven-layout fixture suite includes an explicitly
E1004 explicit, hash-checked color-candidate preview. A new original Sunburst White-throated Sparrow color
master, all five Spectra dithering studies, optional art adaptations and native BMP export
are available for review. Color/botanical/scientific approval and native appearance remain owner
acceptance gates; the candidate has not been activated. Physical orientation, refresh/color calibration and delivery remain M6B. See
[M5.5 commands and limitations](M5_5_RENDERING.md).

### Current review state

M1 through M5.5 software is merged. The owner accepted the revised Northern Flicker artwork/layout and
the full-body Sunburst White-throated Sparrow. Latest bird heard now uses the larger subject
fit and defaults to Floyd–Steinberg. Other generated candidates remain unapproved
until separately reviewed. M5/M5.5 software is consolidated into main through PR #17.
M6A software implementation has started; physical-display acceptance remains necessary.

### Screen-specific QR destinations (owner request)

These destinations apply to the OG/E1003 dashboards, not the E1004 art plate.

- **Backyard (owner revision, November 9):** retain the **Learn & Listen** label, but open
  BirdNET-Go's latest detection for the bird displayed, including its backyard recording where
  available. Use the latest event ID, including when the displayed observation spans several
  detections. Empty data falls back to BirdNET's dashboard. Do not upload home audio externally.
- **Activity:** BirdNET-Go's main `/ui/dashboard` page with its activity chart.
- **Field Guide:** BirdNET-Go details for the study bird, with the dashboard as an empty-state fallback.

M6A retains the latest Backyard detection destination and Learn & Listen label;
Activity and Field Guide retain their contextual routes.
Verify phone playback/scanning alongside TRMNL physical checks, then verify other devices in M6B.

### Current action

M6A software is available; the owner is assembling a separate OG, so hardware/playlist/phone
gates remain open. Do not change the existing paired device. See [M6A setup](M6A_DELIVERY.md).
The owner requested M6B next and confirmed neither Seeed device is ready. M6B's first bounded
software slice adds dry-run-first, lossless native BMP handoff bundles for E1003/E1004.
Firmware-specific transport and physical acceptance remain open; exporting is not delivery.
See [M6B handoff and remaining gates](M6B_DELIVERY.md). M7 deployment/admin and on-demand
seasonal E1004 jobs remain later work.
Separately review the first E1004 color master before M6B art activation; its unapproved state
does not block OG work. Do not promote that candidate automatically. The original M1 assignment remains in
[CODEX_FIRST_TASK.md](CODEX_FIRST_TASK.md) as historical setup guidance.
