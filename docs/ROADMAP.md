# Milestone roadmap

## Active priority — integrate the working Terminus OG (owner update, November 10)

The owner accepted M6A behavior and selected **M7 OG-first** as the next build.
Run the existing OG delivery loop persistently on Unraid and add a local admin UI.
E1003, E1004 and Portal are deferred display entries. See [M7 OG deployment](M7_OG.md).

The owner has assembled the **Seeed TRMNL 7.5-inch OG DIY Kit (800x480 monochrome)**
and selected **local BYOS**. Initial hardware commissioning used an existing BYOS server;
the owner has now resumed Bird app integration. A custom BYOS server remains deferred.
Cloud registration,
a paid BYOD license and Webhook Image configuration are not prerequisites for this path.
The owner now reports the OG working through Terminus at `http://192.168.1.249:2300` and has
resumed M6A.5 integration. Record firmware/version/reliability evidence; do not replace the
working server or firmware as a prerequisite. The foreground adapter is implemented for
review; authenticated handoff and the first physical Backyard refresh passed. Full playlist
and long-run hardware reliability remain open. See [M6A.5](M6A5_TERMINUS.md).

| Order | Milestone | Acceptance gate |
| --- | --- | --- |
| Now: M6A.1 Local server commissioning | Select and deploy an existing compatible BYOS server on Unraid; assess Terminus first. Persist configuration/device state and record the LAN URL. | Local management page opens; service survives a restart; no public exposure or changes to BirdNET-Go/MQTT/HA. |
| M6A.2 Connect this kit | Record firmware version and MAC locally; configure the kit's API server address through its Wi-Fi setup portal; register/provision it on our server. | Local server reports the device checking in; a basic test image displays after a wake cycle. No cloud license required. |
| M6A.3 First bird screen | Manually load one existing, clearly dated Backyard PNG through the selected server's supported image workflow. No live integration or new art generation required. | Correct 800x480 orientation, readable text/artwork, phone QR works on LAN; repeat refresh succeeds. Record physical result. |
| M6A.4 Hardware reliability | Test power cycle, server restart, unavailable server and recovery; then manually configure the three-screen playlist if supported. | Device recovers and rotates correctly; record refresh timing and retained-screen behavior rather than assuming them. |
| Now: M6A.5 Bird app to Terminus | Poll fresh BirdNET data; prioritize Latest Bird Heard on a newer event, otherwise rotate every Activity page and Field Guide at a configurable interval using reversible verified handoff. | Authenticated installed API check, native pixel round-trip, observed device refresh, unchanged skips, source staleness, failure/last-good and restore pass. |
| Later: M6B / M6C / M7 / M8 | Optional E1003/E1004 delivery and Portal color LCD, integrated Unraid admin/deployment, seasonal jobs and gift finish. | Preserve existing profile-specific gates below; none blocks this kit's first working screen. |

Do not make building a custom BYOS implementation, the multi-device admin UI, MQTT integration,
new artwork, or seven fresh review renders prerequisites for **hardware commissioning**.
This sequencing update preserves the existing application/rendering review requirements when
software development and PR handoffs resume. Existing rendered images used for commissioning
must be identified as dated snapshots, not presented as fresh live previews.

The M0–M8 table below retains the broader development roadmap. This active sequence supersedes
the earlier cloud-first M6A setup and the previous request to prioritize M6B software next.

| Milestone | Scope | Acceptance gate |
| --- | --- | --- |
| M0 Foundation | This repo, Codex instructions, sample fixture, CI scaffold | Docs readable, lint + smoke tests run |
| M1 Offline Backyard renderer | Deterministic Pillow rendering and native 800x480 1-bit PNG, real QR, tests | Human approves preview at native size |
| M2 Remaining layouts | Activity heatmap and Field Guide, shared header/QR components | All 3 previews, QR scan, no clipped text |
| M3 Read-only BirdNET-Go | Version 20261031 API validation, adapter, normalization, cache | Compare 24h totals and recent detections against app |
| M4 Selection engine | Recent/rare/first-ever, confidence thresholds, daylight saving handling | Edge-case tests for false discoveries and stale data |
| M5 Illustration studio | BirdNET-Go reference images → opt-in OpenRouter line art; licensing, manual review, catalog; larger latest-bird Backyard portrait | One owner-approved Northern Flicker illustration, fallback and latest-event identity |
| M5.5 Dashboard profiles + portrait bird art | Preserve default OG 800x480 1-bit dashboard; add E1003 1872x1404 16-gray versions of the same three dashboard screens; E1004 becomes a separate 1200x1600 portrait, six-color natural-history art plate with bottom bird information | Three dashboard layouts on OG and E1003, plus the E1004 art plate; native format/palette, dashboard QR, scientific review, rare-priority rolling-24h unique-species queue and simulated 15/20-minute rotation; no device required |
| M6A OG DIY device-first BYOS | Commission local server, pair assembled kit, show static Backyard image and verify hardware before resuming automatic Bird app delivery | M6A.1–M6A.5 above; readable screen, working LAN QR, refresh and recovery |
| M6B Seeed transport adapters (optional hardware) | E1003 high-resolution dashboard delivery and E1004 portrait art delivery; verify orientation, six-color fidelity, independent refresh and failure isolation | On-device dashboard QR/readability and art/caption accuracy; E1004 15/20-minute rotation and busy-refresh checks; missing Seeed hardware does not delay OG |
| M6C Facebook Portal full-color LCD (optional hardware) | Repurpose the owner's Portal with TRMNL Display and add a native-resolution RGB profile for Latest Bird Heard, Activity and Field Guide | Confirm model and viewport, verify a native RGB test frame through local BYOS, then test all dashboard pages, QR targets, rotation and reconnect on the Portal |
| M7 Unraid multi-device deployment + admin UI | One Docker app, persistent device registry and secrets, LAN-only settings/preview/health; separate dashboard playlists and rare-priority portrait art rotation | Configure the OG and any commissioned optional displays independently, including E1004 rolling-24h species queue and 15/20-minute cadence; fault-isolated publish/last-good/backup and reboot/security/rollback tests |
| M8 Christmas finish | Print/mount enclosure or fridge bracket only for devices available; power, kitchen and office readability | Stable, delightful family-ready gift even when only the spare OG is available |

Rule: each milestone should be a small reviewable PR; split further if necessary. Deploying an existing BYOS server on Unraid for hardware commissioning is now the immediate priority; full Bird app deployment remains M7. See [multi-display design and Docker admin UI requirements](MULTI_DISPLAY.md). The existing TRMNL OG is a non-negotiable fallback; the E1003/E1004 must be optional, independently configurable additions.

### M6C: Facebook Portal full-color dashboard

TRMNL documents a [Portal setup path](https://trmnl.com/blog/meta-portal/) using its
Android TRMNL Display app. The guide covers installing the app over USB with ADB,
connecting to a self-hosted BYOS server, and selecting full-color presentation.
Try the existing LAN Terminus server first and verify that the installed app and server
deliver and display an RGB test image at the intended size.

The owner confirmed the original first-generation Portal. Target its
[10-inch, 1280×800 panel](https://about.fb.com/news/2018/10/introducing-portal/)
with a 1280×800 landscape RGB PNG. During commissioning, verify that TRMNL Display
uses the full panel and shows the entire image at the correct aspect ratio.

- Render native RGB PNGs with full-color bird artwork, smooth tones and typography sized
  for the LCD. Use a labeled color scale with readable contrast on Activity. Carry over
  the three dashboard layouts, including every Activity continuation and contextual QR.
- Give the Portal its own playlist and refresh settings. Verify that Terminus preserves
  color and aspect ratio, that the app shows the entire frame, and that the Portal
  resumes updating after sleep, app restart or temporary network loss.
- Register the Portal as an optional display in M7. Keep its delivery and health state
  separate so a Portal failure does not interrupt OG or Seeed updates.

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

The earlier action below is superseded by the device-first M6A.1–M6A.5 sequence above. E1004 art approval does not block commissioning this OG DIY kit.

The owner's Activity pagination request resumes a bounded rendering feature while preserving
that hardware sequence. M6B's local BMP handoff preparation remains available; actual delivery
and physical acceptance are open. See [M6B handoff](M6B_DELIVERY.md).

### Earlier software review gate

Review the M5.5 native previews and separately approve the first E1004 portrait-art master before hardware delivery. Keep the spare OG functional without Seeed hardware. Do not
promote an unapproved candidate or start M6 delivery. The original M1 assignment remains in
[CODEX_FIRST_TASK.md](CODEX_FIRST_TASK.md) as historical setup guidance.
