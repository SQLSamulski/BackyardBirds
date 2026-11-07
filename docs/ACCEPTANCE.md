# Acceptance and testing

## M0 scaffold
- `python -m backyard_birds` runs without network.
- `ruff check .` and `pytest -q` pass.
- No secret, API key, authenticated URL or real household recording committed.

## Visual acceptance (each screen)
- 800x480 exactly, final mode `1` PNG.
- Render all user-visible text deterministically; no accidental overlapping, truncation or illegible tiny labels.
- QR is actually scannable from the physical display on a phone attached to home Wi-Fi and opens the intended working BirdNET-Go page (later M3/M6).
- Actual TRMNL accepts file size/format; display remains responsive after multiple cycles.
- Native size preview reviewed by a person, not only a scaled-up image.
- All three layouts contain the contextual QR.

## Data and novelty
- Rolling 24-hour totals match BirdNET-Go for same instant/window and include boundary cases at midnight/DST.
- Last-heard shows separate acoustic detections and source-specific timestamps.
- No first-ever claim on missing history, low confidence, or a duplicate; an approved first-ever event appears and expires predictably.
- `Rare finds` means uncommon in the backyard's history, not globally threatened status.

## Failure cases
1. BirdNET-Go offline: show last-known-good image with a visible stale timestamp and health indication; retries bounded.
2. Source picture unavailable: approved illustration or monochrome photo/placeholder fallback; no blank panel.
3. No recent detections: explanatory empty state; no fabricated birds.
4. Model/OCR/generation unavailable: illustration job fails safely; screens still publish.
5. TRMNL webhook rejects image or network is offline: record error, keep last-known-good; no update storms.
6. Low-confidence one-off novelty: do not celebrate a false first-ever event.

## Operational rollback
Versioned container releases + persistent volume backups; revert pinned image without deleting state. Home Assistant, BirdNET-Go, and MQTT remain unmodified.
