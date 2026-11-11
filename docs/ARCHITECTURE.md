# Architecture

## Design intent

A maintainable read-only companion to BirdNET-Go that renders attractive, scientifically responsible bird field-guide screens for the kitchen and office e-ink displays (with the TRMNL OG as the guaranteed fallback). Reliability and observability beat clever integrations.

## Modules planned

- **Client:** read BirdNET-Go API with timeouts; normalize its current v2 responses and detect schema changes. Verify real endpoint paths against installed version 20261031 before implementing.
- **Domain:** immutable detection records, timezone-aware aggregation, novelty/rarity rules, approval states, and stable species IDs.
- **Artwork:** locally approved/attributed catalog; reference-photo fallback; background OpenRouter generation with explicit permission, quota, and approval.
- **Renderer:** deterministic Pillow layouts, text and dashboard QR via `qrcode`; existing 800x480 1-bit OG dashboard is the default. M5.5 adds E1003 1872x1404 grayscale versions of the same dashboards, and a separate E1004 1200x1600 portrait six-color art plate with bottom bird information.
- **Publisher:** M6A's separate `publish-og` command sends validated OG PNG bytes to hosted TRMNL Webhook Image instances; dry-run is the default, with explicit local configuration and `--execute` required for uploads. Manifest hashes/freshness, attempt cooldowns and per-endpoint last-good state gate delivery. Hardware acceptance is pending. M6B validates optional Seeed local transport. A publisher failure for one device must never block another. See [M6A setup](M6A_DELIVERY.md).
- **State:** local SQLite snapshots under `BACKYARD_BIRDS_DATA_DIR` (M3); asset persistence follows
  in the illustration milestone. Never opens BirdNET-Go's database.

The owner-resumed **M6A.5 local path** uses `terminus-run`: read-only BirdNET polling,
latest-event priority, dynamic continued Activity pages and Field Guide rotation. Two owned
native-image slots and a manual playlist provide verified, reversible Terminus handoff without
replacing BYOS or firmware. The first physical Backyard refresh passed; the foreground Windows
trial still needs long-run hardware acceptance and M7 persistent Unraid packaging. See
[Terminus integration](M6A5_TERMINUS.md).

## M3 implementation boundary

`birdnet.py` handles the verified v20261031 HTTP contract and minimal normalized records;
`cache.py` commits complete per-source snapshots to local SQLite; `live.py` builds rolling
display data; `sync.py` stages all three local PNGs and exposes freshness in `status.json`.
The CLI makes acquisition explicit. Fixture and cache rendering never contact the LAN.
See [M3 details](M3_BIRDNET.md) for verified endpoints, time semantics and acceptance evidence.

M3 is an on-demand command, not a polling service. Species are ranked by sound-event count
with scientific-name ties. Its Field Guide is explicitly a 24-hour list, without persistent
catalog/discovery IDs or rarity classifications. M4 owns those decisions. Each PNG is replaced
atomically after all three render successfully; a set-wide filesystem transaction and publishing
are outside this milestone.

## M4 selection boundary

`selection.py` owns a pure history/state transition and a source-isolated SQLite store. The CLI
now requests a complete bounded retained-history enumeration. Its first successful import seeds
known species and stable catalog IDs; later new species can become confirmation candidates.
Local owner approval is required for the temporary **New in this record** highlight. This does
not establish lifetime first-ever presence. Full history remains read-only, with only aggregate
catalog/continuity/selection state persisted in `selection.sqlite3` alongside the rolling cache.

Priority is approved discovery > uncommon in the prior backyard record > confirmation-qualified
most-heard species > explicitly model-classified fallback. Eligible current features have a
bounded hold to prevent flapping. Stale data never advances history or announces a discovery.
History failure can degrade to fresh rolling data with rarity unassessed. Missing/reused anchors,
large observation gaps and changed policies disable novelty until a deliberate rebaseline that
preserves all known-species IDs. See [M4 selection rules](M4_SELECTION.md).

## Data flow

1. Poll BirdNET-Go read-only API on a bounded interval.
2. Normalize detections, distinct species, and previous detections.
3. Calculate rolling 24h totals/heatmap in local time, preserving correct UTC instants across DST changes.
4. Determine eligible first-ever/seasonal discoveries from confirmed history; do not auto-claim first-ever if historical data is unavailable.
5. Backyard displays the latest non-false-positive event (UTC timestamp, then event ID). M4's
   history/rarity/discovery evaluation remains available separately; the owner's M5 request
   supersedes its earlier use as the portrait selector.
6. Resolve cached approved/bundled or owner-enabled generated engraving. An explicitly enabled
   missing-art sync may generate one budgeted full-body text engraving before rendering. A cached
   licensed photo remains a legacy fallback; with no usable art, use a readable text-only panel.
   Never display a generic bird or pending-art message. Generated display is not human approval.
7. Generate the three dashboard families and all Activity continuation pages to temporary files;
   validate dimensions/mode, encoded QR, byte size and status. Replace images and then the
   current manifest, whose dynamic playlist lists every eligible page. See [Activity pages](ACTIVITY_PAGES.md).
8. Publish only validated images; expose health/freshness for troubleshooting.

## Planned multi-display strategy (M5.5–M7)

One collector/cache and approved illustration catalog feed one or many independently configured devices. Store a persistent display registry with id, friendly name, native render profile, transport/credential reference, enabled flag, playlist or pinned screen, refresh interval, preview and last-good/failure status. Deliver per-device native images using independently tested transport adapters. Device settings and status must be manageable via a LAN-restricted Docker-hosted configuration UI by M7; no such UI currently exists. The spare TRMNL OG alone remains a fully supported deployment, and optional Seeed delivery may not delay it.

Keep original, licensed, reviewed artwork masters in persistent storage. All high-resolution and color variants must be derived from source masters, not scaled from 186x137 or 386x340 mode-1 thumbnails. Color artwork requires independent owner review. E1004 retains its dated last-good accepted color plate when art is unavailable; it does not fall back to an OG engraving or dashboard. Do not change BirdNET-Go or Home Assistant integrations to accommodate the display variants.

E1004 has a distinct `art_plate` content mode rather than a dashboard playlist. Its selector
deduplicates the current rolling 24-hour detections by scientific species key, prioritizes
historically Rare species within that pool, and plans 20-minute slots (15 minutes configurable).
Keep art selection, asset generation/review, native six-color rendering and physical scheduling
separate. Use profile/style-specific master variants under each species so an E1004 art plate
cannot replace the OG/E1003 engraving. Restrained species/date inscriptions come from normalized observations, never text painted by
the image model; sourced accounts remain in metadata/details rather than a paragraph on the plate. No historical Audubon plate is an asset.
Empty/stale inputs stop art rotation and preserve the dated last-good plate. A device-busy state
cannot create overlapping refreshes, a generation loop or a failure on the dashboard devices.

See [multi-display implementation and acceptance plan](MULTI_DISPLAY.md).

## TRMNL strategy

The Activity plate groups the rolling window's actual event timestamps by local clock hour,
separately from the original minute-anchored UTC bins used for normalization. Its 14 observation
columns (6 AM–7 PM), Morning (midnight–6 AM) and Night (8 PM–midnight) summaries preserve
all counts, including DST folds/gaps.
Both occurrences of a repeated local hour combine in its clock-hour column. The QR opens the
main BirdNET-Go dashboard. Synthetic hourly fixtures regroup their supplied bins by local start
hour; no fractional-hour precision is invented from fixture aggregates.

TRMNL OG = 800x480, black and white. We can use multiple private plugin screens in a playlist, **subject to actual account/firmware capabilities**. Avoid assuming one webhook rotates three independently unless verified. Keep a common QR component across all.

Images must remain legible at native resolution. Target conservative PNG size pending physical testing; don't bake the detailed high-resolution mockups directly into the panel.

## House illustration

The reusable house sketch matches the supplied owner photo. After review of window placement
and uniform sizing, the owner accepted `assets/property-engraving.png`. Its full-resolution
master produces a 208×104 mode-1 derivative for the shared header. Missing/unreadable art falls
back to the labeled provisional study, then the house placeholder. Rendering stays offline;
no generation job runs on refresh. The source photograph is not packaged or committed.

## Network and security

- BirdNET-Go: private local endpoint; no external exposure required.
- MQTT: existing integration untouched; optional notification of fresh sound events.
- Phone QR: Backyard's Learn & Listen opens the displayed bird's latest BirdNET detection; Activity and Field Guide
  retain contextual, LAN-reachable BirdNET-Go links. Validate the exact species, playable audio,
  destination and fallback on a phone. No audio is sent to the illustration provider.
- TRMNL publishing may require outbound internet to the hosted TRMNL service.
- No credential in code, fixtures, logs, PRs, or repository files.

## Service lifecycle

Future Unraid deployment: separate container, non-root if practical, read-only BirdNET API access, persistent appdata volume, health checks, restart policy, pinned image tags, rollback to last known good release.
