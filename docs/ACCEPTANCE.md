# Acceptance and testing

## M0 scaffold
- `python -m backyard_birds` runs without network.
- `ruff check .` and `pytest -q` pass.
- No secret, API key, authenticated URL or real household recording committed.

## Visual acceptance (each existing OG dashboard screen)
- 800x480 exactly, final mode `1` PNG.
- Render all user-visible text deterministically; no accidental overlapping, truncation or illegible tiny labels.
- QR is actually scannable from the physical display on a phone attached to home Wi-Fi and opens the intended working BirdNET-Go page (later M3/M6).
- Actual TRMNL accepts file size/format; display remains responsive after multiple cycles.
- Native size preview reviewed by a person, not only a scaled-up image.
- All three layouts contain the contextual QR.

## Planned M5.5 device-role acceptance

- Every PR must present seven fresh renders in its description and user handoff: three OG,
  three E1003 and one actual six-color E1004 art plate. Use the same newly fetched source
  snapshot, identify timestamp/profile/artwork status, verify all native formats and six QR
  codes, and link each native PNG when showing a contact sheet. Original art may be cached;
  review PNGs must be newly rendered. Label candidate/fixture fallbacks outside the art and
  report incomplete coverage explicitly. This also applies to documentation-only PR changes.

- OG remains 800×480 mode `1`, with all three dashboards; E1003 has native 1872×1404,
  16-level grayscale versions of those same dashboards. Their contextual QR codes decode.
- E1004 renders one **1200×1600 portrait art layout**, not the three dashboards. Verify the
  six-color palette, full scientifically reviewed artwork and readable bottom bird caption.
  No QR is required for this art-only profile; no actual Audubon plate is copied or reused.
- E1004 color refinement: substantial hand-colored bird-and-seasonal-botanical art on white,
  with only restrained names/date lettering. No dashboard divider, paragraph or status badges.
  Independently review anatomy, botanical plausibility, color and native appearance. Verify
  actual six-color indices, BMP palette/nibble/row round-trip and 960,000-byte packed payload.
  Compare all five methods and the calibration plate; browser preview is not physical proof.
- The layout matrix is three OG dashboards, three E1003 dashboards and one E1004 art plate.
  Test native previews, palette/mode, caption bounds, identity/provenance and dashboard QR.
- Test deduplication by species, rolling-24h expiry, rare priority only within the eligible
  window, 15/20-minute simulated rotation, identical-plate skip, empty/stale last-good behavior
  and midnight/DST. A past catalog rarity alone never enters the art queue.
- Physical portrait mapping, color quality, refresh latency/busy state and delivery are M6B
  hardware gates; this documentation is not implementation or on-device test evidence.

## Data and novelty
- Rolling 24-hour totals match BirdNET-Go for same instant/window and include boundary cases at midnight/DST.
- Last-heard shows separate acoustic detections and source-specific timestamps.
- No first-ever claim on missing history, low confidence, or a duplicate; an approved first-ever event appears and expires predictably.
- `Rare finds` means uncommon in the backyard's history, not globally threatened status.

## Failure cases
1. BirdNET-Go offline: show last-known-good image with a visible stale timestamp and health indication; retries bounded.
2. Source picture unavailable: approved illustration or monochrome photo/placeholder fallback; no blank panel.
3. No recent detections: explanatory empty state; no fabricated birds.
4. Model/OCR/generation unavailable: illustration job fails safely; cached rendering remains available. M6A delivery refuses a manifest reporting failed missing-art preparation and retains the last successful device image.
5. TRMNL webhook rejects image or network is offline: record error, keep last-known-good; no update storms.
6. Low-confidence one-off novelty: do not celebrate a false first-ever event.

## Operational rollback
Versioned container releases + persistent volume backups; revert pinned image without deleting state. Home Assistant, BirdNET-Go, and MQTT remain unmodified.
