# Multi-display e-ink plan (M5.5, M6, M7)

## Goal and purchase-independent priority

One **BackyardBirds** service and one read-only BirdNET-Go data/cache pipeline must serve one, two, or all three e-ink devices **concurrently**. The spare **TRMNL OG 7.5-inch** is the guaranteed Christmas fallback: it must remain fully functional if no Seeed Studio device is purchased, available, or delivered in time. Adding Seeed devices must not break an existing TRMNL deployment. No hardware purchase is necessary to finish offline M5.5.

M5.5 implements offline native rendering and one-shot art-rotation simulation; see [commands and review gates](M5_5_RENDERING.md). M6A adds dry-run-first OG image publishing; [physical acceptance](M6A_DELIVERY.md) remains pending assembly of a separate OG. Seeed transport (M6B) and Docker/admin UI (M7) remain planned. The first E1004 color master still needs separate scientific/native review.

## Display profiles

| Profile ID | Device and role | Native output pixels | Output constraints | Proposed delivery |
| --- | --- | --- | --- | --- |
| `trmnl_og` | TRMNL OG 7.5-inch | 800 × 480 | Pillow mode `1`, true 1-bit black/white; preserve existing layouts and real QR | TRMNL private-plugin pathway, verified on actual OG hardware before relying on rotation |
| `seeed_e1003` | Seeed reTerminal E1003 10.3-inch; high-resolution versions of the same three dashboards | 1872 × 1404 landscape | 16-level grayscale with carefully controlled linework and photo/engraving processing | ESPHome/compatible local image transport **subject to device/firmware testing** |
| `seeed_e1004` | Seeed reTerminal E1004 13.3-inch; slow-refresh bird art piece | 1200 × 1600 portrait | Six native e-ink colors (black, white, red, yellow, green, blue), selective dithering, black contours; bird information at bottom | Seeed_GFX preprocessed 4bpp BMP/SD reference path; network transport and physical portrait mapping **require M6B verification** |

No global `SCREEN_SIZE` switch should force all devices into the same dimensions. Preserve current default output, CLI behavior, and 800 × 480 mode-1 tests; add explicit profiles rather than replacing the legacy renderer. Profile specific layout coordinates and type sizes should be independently designed, not only scaled from an 800 × 480 bitmap.

## Artwork and test strategy (M5.5)

- Preserve **full-resolution, licensed, original** reference/generated assets and review metadata. Scientific-name keying, reference attribution, owner approval, AI budget rules, and deterministic layout all stay intact.
- Render from the original approved master for each native-size derivative. Never upscale a cached 186 × 137 or 386 × 340 1-bit display derivative to fake high-resolution quality.
- E1003: grayscale conversion to sixteen actual tone values; protect white paper, high-contrast contours, hatching and text from muddy gray fields.
- E1004: use a separately reviewed, substantially hand-colored bird-and-botanical portrait master. Convert deliberately to the native six-color palette; protect inscription legibility. Missing accepted color artwork retains the dated last-good plate, rather than substituting an OG engraving or dashboard. A monochrome composition preview is only an explicit technical study, not final art-direction acceptance.
- Emit native-resolution PNGs and contact sheets for **seven profile/layout combinations**: three OG dashboards, three E1003 dashboards and one E1004 art plate. Validate dimensions, permissible palette/mode, typography, stale/sample status, artwork provenance and no clipping. Decode full-image QR and check quiet zones on the dashboard profiles. Include empty/stale and long scientific-name cases; the art plate has no required QR.
- The exploratory E1003/E1004 demonstration is **not** proof of firmware or physical color accuracy. Run on-device contrast, refresh latency, QR and delivery testing in M6.

### M5.5 acceptance gate

OG and E1003 independently render **Backyard, Activity and Field Guide**; E1004 renders its distinct **portrait art plate** from the same synthetic fixture/cache without contacting the LAN. Require deterministic tests and readable native-size previews. Existing OG 800 × 480 1-bit output remains backward-compatible. Test E1004 species deduplication, rolling-window expiry, rare priority, fair rotation, simulated 15/20-minute slots, identical-image skip, midnight/DST and empty/stale behavior. Production artwork changes remain subject to owner approval and provenance checks.

## E1004 portrait art direction and rotation

This display is an art piece rather than a dashboard because of its slow refresh. Compose an
original natural-history plate in the aesthetic of **John James Audubon — *Birds of America***:
lifelike full birds, careful feather detail, appropriate botanical/habitat elements, considered
color and generous white space. Never use, trace, crop, recolor or reproduce an actual plate.
Modern scientific accuracy in anatomy, proportions, plumage, field marks, taxonomy and plausible
behavior takes precedence over historical composition. The supplied plate is direction, not an asset.

Reserve a small lower inscription for the common name, italic scientific name and observation
date. No divider, paragraphs, detection clock, Rare badge or technical labels. Color belongs to
the bird and integrated seasonal botanical setting, on clean white paper. Rich notes, sources
and review status stay in metadata/details. Typeset lettering independently of the image. Audio does not
establish individual count, sex, age or depicted behavior; representative individuals must not
be described as the specific birds observed. Omit dashboard statistics, charts, recently-heard
lists and the house/header rail. A navigation QR is not required.

Keep separate full-resolution, reviewed art masters keyed by species, profile and style; do not
replace the OG/E1003 engravings. Generation follows the existing budget, provenance and review
workflow, outside the rotation loop. This plan does not authorize new paid art jobs.

- Build the eligible pool from **unique species in the rolling last 24 hours**, using normalized
  scientific identity. Repeated detections are not separate rotation entries.
- Prioritize species classified **Rare** by the historical backyard policy only when detected
  within that window. Give them earlier slots/emphasis while still cycling the other eligible
  species; a historical rarity alone cannot enter the pool. Keep ordering deterministic/testable.
- Default to one plate every **20 minutes**, configurable to **15 minutes**. This cadence is
  independent of source polling; new clips do not trigger immediate physical refreshes.
- Re-evaluate eligibility before each slot and expire birds outside the window. Skip identical
  uploads, including a single-species queue. Honor device-busy state without overlapping refreshes.
- Empty/stale input stops rotation and retains a truthfully dated last-good plate, with freshness
  visible in health/status. Never backfill with an older bird and imply a current detection.
  If no reviewed plate is available, keep the last-good image and report the unavailable asset;
  do not publish a pending illustration or fabricate an observation.

M5.5 includes selectable server-side color conversion, actual quantized previews, calibration
and 4bpp BMP/raw-code exports; see [Spectra color plan and evidence](SPECTRA_COLOR.md).
Seeed's current TRMNL firmware is monochrome on E1004. The documented full-color SD-card BMP
example is the export compatibility target, not a claim of a deployed network transport.
M5.5 validates this selection and rendering offline. M6B verifies actual portrait orientation,
color fidelity, physical refresh latency and the safe 15/20-minute schedule on the device.

## Independent device configuration (M6/M7)

Use a **display registry** containing zero or more devices (not a one-device global configuration). Each device gets its own:

- Stable `id`, friendly name and `profile`; an enabled/disabled switch.
- Delivery transport (`trmnl` or a validated local E1003/E1004 implementation), endpoint/device reference and **secret reference**, not secret values committed to Git.
- Content mode: dashboard playlist/pinned layout for OG/E1003, or portrait art rotation for E1004; optional feature overrides, independent cadence and orientation. E1004 also has its rolling-24h species queue and rare priority.
- Per-device last successful render/publish, last error, age/stale status, next refresh, and last-known-good image.
- Preview for every layout at the **selected device's native pixel resolution**, plus a deliberate **Test refresh** action once the adapter exists.

A single BirdNET-Go poll and local persisted source feeds all device renderers. Rendering/publishing must isolate failures: an unavailable E1004 cannot prevent the TRMNL or E1003 from updating, and vice versa. Preserve a last-known-good image **per device and screen**. Avoid needless reuploads when image content is unchanged; respect e-ink refresh limitations.

### Non-secret configuration sketch (illustrative, NOT implemented)

```yaml
displays:
  - id: kitchen-fallback
    name: Kitchen TRMNL
    enabled: true
    profile: trmnl_og
    transport: trmnl
    content_mode: dashboard
    playlist: [backyard, activity, field_guide]
    refresh_minutes: 30
    credential_env: TRMNL_KITCHEN_TOKEN
  - id: office
    name: Brittany Office
    enabled: false
    profile: seeed_e1003
    transport: local_image
    content_mode: dashboard
    playlist: [backyard, field_guide]
    refresh_minutes: 30
  - id: kitchen-color
    name: Kitchen Color
    enabled: false
    profile: seeed_e1004
    transport: local_image
    content_mode: art_plate
    orientation: portrait
    rotation_minutes: 20  # configurable to 15; independent of source polling
    observation_window_hours: 24
    unique_species: true
    prioritize_rare: true
```

Device identifiers and transports/variables are design examples; exact adapters, firmware, URLs and update cadence must be verified at M6. **Do not install or modify Home Assistant, ESPHome, BirdNET-Go or TRMNL settings without explicit owner approval.**

## Unraid Docker configuration and monitoring (M7)

The initial repository **does not currently implement a configuration web UI**. Add a lightweight **local-only admin interface** to the future BackyardBirds Docker service by M7, rather than requiring editing the Docker image or spinning up three containers:

- **Displays:** list/add/edit/remove/disable devices; assign profile, transport, content mode, orientation and cadence; configure dashboard playlists or E1004 species rotation; clearly designate the OG fallback.
- **Preview:** all three dashboards for OG/E1003, and the current/next portrait art plate and eligible queue for E1004, at native resolution with the latest output timestamp; no accidental production upload from a preview.
- **Spectra 6 Preview (M7 UI):** integrate the offline conversion engine and comparison artifact into the planned Docker UI, with per-device brightness/gamma/contrast/saturation, white point, neutral protection, all five dithering methods/strength, actual quantized output, palette coverage and calibration previews. This web UI is not implemented by the static M5.5 `review.html` artifact.
- **Health:** service/BirdNET source freshness, every device's last refresh and failure, last-known-good state; manual refresh/test publish guarded by explicit action.
- **Settings:** non-secret configuration stored in persistent Unraid appdata, with import/export and backup; credentials via environment variables or protected secret files, **never rendered back as values**.
- **Security:** LAN-only by default, authentication or equivalent intentional access restriction, no public port exposure or public internet access, safe input validation and bounded actions.

Start with a documented declarative config loader and CLI if needed for M6. The **UI is a required acceptance deliverable for M7**, not a claim that Docker/Unraid automatically supplies an app settings screen. One service instance is the default; no duplicate BirdNET-Go polling or conflicting device writes.

## Delivery priority and rollout

1. **M5.5:** three OG dashboards, three E1003 dashboards and one E1004 portrait art layout with simulated rotation. OG stays first-class and is always runnable.
2. **M6A:** end-to-end TRMNL OG publishing/playlist plus correct species-specific learn/listen QR on Backyard; Activity/Field Guide link correctly. This is the **minimum Christmas hardware path**.
3. **M6B:** optional E1003 dashboard and E1004 portrait-art adapters and physical tests. Verify the E1004 15/20-minute cadence and busy-state handling. Ship independently; do not block M6A if hardware is unavailable. Confirm exact firmware and endpoint behavior before committing to any adapter.
4. **M7:** single-container Unraid deployment + persistent config and local admin UI with three simultaneous devices; backup/restore and independent failure recovery. A single OG remains a supported configuration.
5. **M8:** physical placement/mounting and readability on the devices actually available, final gift handoff and monitoring.

The existing M5 illustration review gate still applies. Documentation-only changes are not implementation or test evidence.
