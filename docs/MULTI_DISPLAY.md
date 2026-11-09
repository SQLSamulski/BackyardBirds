# Multi-display e-ink plan (M5.5, M6, M7)

## Goal and purchase-independent priority

One **BackyardBirds** service and one read-only BirdNET-Go data/cache pipeline must serve one, two, or all three e-ink devices **concurrently**. The spare **TRMNL OG 7.5-inch** is the guaranteed Christmas fallback: it must remain fully functional if no Seeed Studio device is purchased, available, or delivered in time. Adding Seeed devices must not break an existing TRMNL deployment. No hardware purchase is necessary to finish offline M5.5.

This document specifies **planned** functionality; it is not yet implemented. M5.5 is an offline rendering milestone; physical publishing is M6, and the Docker-hosted configuration UI is M7.

## Display profiles

| Profile ID | Device | Native landscape pixels | Output constraints | Proposed delivery |
| --- | --- | --- | --- | --- |
| `trmnl_og` | TRMNL OG 7.5-inch | 800 × 480 | Pillow mode `1`, true 1-bit black/white; preserve existing layouts and real QR | TRMNL private-plugin pathway, verified on actual OG hardware before relying on rotation |
| `seeed_e1003` | Seeed reTerminal E1003 10.3-inch | 1872 × 1404 | 16-level grayscale with carefully controlled linework and photo/engraving processing | ESPHome/compatible local image transport **subject to device/firmware testing** |
| `seeed_e1004` | Seeed reTerminal E1004 13.3-inch | 1600 × 1200 | Six native e-ink colors (black, white, red, yellow, green, blue), selective dithering, black contours | ESPHome/compatible local image transport **subject to device/firmware testing** |

No global `SCREEN_SIZE` switch should force all devices into the same dimensions. Preserve current default output, CLI behavior, and 800 × 480 mode-1 tests; add explicit profiles rather than replacing the legacy renderer. Profile specific layout coordinates and type sizes should be independently designed, not only scaled from an 800 × 480 bitmap.

## Artwork and test strategy (M5.5)

- Preserve **full-resolution, licensed, original** reference/generated assets and review metadata. Scientific-name keying, reference attribution, owner approval, AI budget rules, and deterministic layout all stay intact.
- Render from the original approved master for each native-size derivative. Never upscale a cached 186 × 137 or 386 × 340 1-bit display derivative to fake high-resolution quality.
- E1003: grayscale conversion to sixteen actual tone values; protect white paper, high-contrast contours, hatching and text from muddy gray fields.
- E1004: support a separate **optional, separately reviewed** hand-tinted/color master or derivative, retaining the field-guide engraving aesthetic. Convert deliberately to the native six-color palette; avoid turning text or QR into dithered artifacts. If no approved color master exists, use the approved monochrome work on white rather than auto-publishing unreviewed color.
- Emit all three native-resolution PNGs (per screen), plus contact sheets and a deterministic offline test report. Validate dimensions, permissible palette/mode, actual full-image QR decoding, quiet zone, typography, stale/sample status, artwork provenance, and no clipping. Validate three layouts (Backyard, Activity, Field Guide), including empty/stale and long scientific-name cases.
- The exploratory E1003/E1004 demonstration is **not** proof of firmware or physical color accuracy. Run on-device contrast, refresh latency, QR and delivery testing in M6.

### M5.5 acceptance gate

All three named profiles independently render **Backyard, Activity and Field Guide** from the same synthetic fixture/cache without contacting the LAN, with golden-image/tests and readable native-size previews. Existing OG 800 × 480 1-bit output remains backward-compatible. Production artwork changes remain subject to owner approval and provenance checks.

## Independent device configuration (M6/M7)

Use a **display registry** containing zero or more devices (not a one-device global configuration). Each device gets its own:

- Stable `id`, friendly name and `profile`; an enabled/disabled switch.
- Delivery transport (`trmnl` or a validated local E1003/E1004 implementation), endpoint/device reference and **secret reference**, not secret values committed to Git.
- Independent playlist order/rotation or a pinned layout; optional feature overrides; refresh cadence and display orientation.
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
    playlist: [backyard, activity, field_guide]
    refresh_minutes: 30
    credential_env: TRMNL_KITCHEN_TOKEN
  - id: office
    name: Brittany Office
    enabled: false
    profile: seeed_e1003
    transport: local_image
    playlist: [backyard, field_guide]
    refresh_minutes: 30
  - id: kitchen-color
    name: Kitchen Color
    enabled: false
    profile: seeed_e1004
    transport: local_image
    playlist: [backyard, activity, field_guide]
    refresh_minutes: 60
```

Device identifiers and transports/variables are design examples; exact adapters, firmware, URLs and update cadence must be verified at M6. **Do not install or modify Home Assistant, ESPHome, BirdNET-Go or TRMNL settings without explicit owner approval.**

## Unraid Docker configuration and monitoring (M7)

The initial repository **does not currently implement a configuration web UI**. Add a lightweight **local-only admin interface** to the future BackyardBirds Docker service by M7, rather than requiring editing the Docker image or spinning up three containers:

- **Displays:** list/add/edit/remove/disable devices; assign profile, transport, playlist, orientation, update cadence; clearly designate the OG fallback.
- **Preview:** native-resolution previews of all three screens for each device and the latest output timestamp; no accidental production upload from a preview.
- **Health:** service/BirdNET source freshness, every device's last refresh and failure, last-known-good state; manual refresh/test publish guarded by explicit action.
- **Settings:** non-secret configuration stored in persistent Unraid appdata, with import/export and backup; credentials via environment variables or protected secret files, **never rendered back as values**.
- **Security:** LAN-only by default, authentication or equivalent intentional access restriction, no public port exposure or public internet access, safe input validation and bounded actions.

Start with a documented declarative config loader and CLI if needed for M6. The **UI is a required acceptance deliverable for M7**, not a claim that Docker/Unraid automatically supplies an app settings screen. One service instance is the default; no duplicate BirdNET-Go polling or conflicting device writes.

## Delivery priority and rollout

1. **M5.5:** all three offline profiles. OG stays first-class and is always runnable.
2. **M6A:** end-to-end TRMNL OG publishing/playlist plus correct species-specific learn/listen QR on Backyard; Activity/Field Guide link correctly. This is the **minimum Christmas hardware path**.
3. **M6B:** optional E1003 and E1004 adapters and physical tests. Ship independently; do not block M6A if hardware is unavailable. Confirm exact firmware and endpoint behavior before committing to any adapter.
4. **M7:** single-container Unraid deployment + persistent config and local admin UI with three simultaneous devices; backup/restore and independent failure recovery. A single OG remains a supported configuration.
5. **M8:** physical placement/mounting and readability on the devices actually available, final gift handoff and monitoring.

The existing M5 illustration review gate still applies. Documentation-only changes are not implementation or test evidence.
