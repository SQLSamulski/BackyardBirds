# M3: Read-only BirdNET-Go

Historical milestone notes: [M4](M4_SELECTION.md) extends `sync` with retained-history selection,
stable catalog IDs and reviewed discovery highlights. The rolling snapshot contract below remains
unchanged; M4 uses a larger configurable page size and keeps its selection state separately.

M3 replaces synthetic numbers with a complete rolling 24-hour API snapshot, caches the minimal
normalized data locally, and renders all three 800×480 mode-1 PNGs. Only an explicit `sync`
connects. MQTT, Home Assistant, BirdNET settings, OpenRouter, Unraid deployment and TRMNL
publishing are untouched. M4 selection and discovery work has not started.

## Run

Install the project with the README's Python 3.12+ instructions, then:

```bash
python -m backyard_birds sync --base-url http://192.168.1.249:8180 --public-url http://192.168.1.249:8180 --data-dir data --output-dir output/live
python -m backyard_birds render --data-dir data --base-url http://192.168.1.249:8180 --screen backyard --output output/cached.png
```

`sync` writes `backyard.png`, `activity.png`, `field_guide.png` and aggregate-only `status.json`.
`render --data-dir` reads an existing cache without making any HTTP requests. Original
`render --fixture` commands remain offline and retain their approved sample pixels.

Shell variables can provide `BIRDNET_BASE_URL`, `BIRDNET_PUBLIC_LAN_URL`,
`BIRDNET_TIMEOUT_SECONDS`, `BACKYARD_BIRDS_DATA_DIR` and `TIMEZONE`. CLI flags override them.
No `.env` loader is implied: export the template values in the shell. The default timezone is
`America/New_York`; it must match the station's timezone because date filters are station-local.
The public URL defaults to the acquisition origin and must be reachable on the phone's Wi-Fi.
Origins must be HTTP(S), without embedded credentials, queries or subpaths. Reverse-proxy
subpaths and authenticated deployments are not supported in this milestone.

## Verified installed contract

Verified on the owner's LAN on 2026-11-07: version `20261031`, build
`2026-10-31T07:34:52Z`, database connected. The implementation also checked the
[pinned upstream API documentation](https://github.com/tphakala/birdnet-go/blob/20261031/internal/api/v2/README.md)
and [detection handler](https://github.com/tphakala/birdnet-go/blob/20261031/internal/api/v2/detections/detections.go).

| Read-only route | Use |
| --- | --- |
| `GET /api/v2/health` | Version, database status and offset-aware snapshot clock |
| `GET /api/v2/detections` | Inclusive local calendar dates, paginated detection records |
| `GET /api/v2/detections/recent` | Independent acceptance comparison |
| `GET /api/v2/analytics/species/daily?date=YYYY-MM-DD` | Independent local-day comparison |
| `GET /api/v2/detections/{id}` | Validate the specific resource used by a QR |
| `/ui/detections/{id}` | Backyard and Field Guide QR destination |
| `/ui/analytics/activity` | Activity QR destination |
| `/ui/dashboard` | Empty-window QR fallback |

The deployed UI bundle explicitly routes to these UI destinations. Their HTML routes returned
HTTP 200; featured detection IDs also resolved through the detail API. HTML 200 alone was not
treated as proof of a working SPA route. The application only needs health and paginated
detections during normal sync; validation endpoints are not extra refresh dependencies.

## Time, counts and consistency

The adapter pins support to version `20261031` and requires a connected database. It anchors
the rolling window to health's offset-aware timestamp, requests all inclusive station-local
calendar dates that cover it, and filters each record to `[as_of - 24 hours, as_of)` in UTC.
The paginated envelope uses `data`, `total`, `limit`, `offset`; requests use `numResults=250`,
`sortBy=date_asc` and increasing offsets. Every page is validated before a snapshot is accepted.

Detection identity is its integer API ID. Normalization keeps only ID, timestamp, common and
scientific names, and confidence. Explicit `false_positive` reviews are excluded. No new
confidence threshold is imposed on the station's remaining events. These are model-classified
sound events, including unverified events, rather than counts of individual birds.

The 24 bins are consecutive 3,600-second UTC intervals, displayed in New York time. They can
start partway through a clock hour; labels include minutes and the window caption shows both
dates and timezone offsets via EST/EDT. Across DST, repeated hours retain separate UTC bins
and missing hours are not fabricated. Second-level boundaries remain exact even though screen
labels show minutes. Midnight does not reset a rolling window.

The installed enhanced API supplies RFC3339 `timestamp` values with offsets. Offset-free
`date`/`time` strings are never used to guess an instant. An upstream legacy database that
reconstructs ambiguous fall-back times incorrectly cannot be repaired by this adapter.

Duplicate IDs, changing totals, malformed records, short pages, incompatible health/schema or
exceeded limits fail the complete fetch. The source API does not provide a transactional
cross-page snapshot; edits that preserve totals can still race a request. A later sync replaces
the entire source snapshot, correcting removed/edited records rather than accumulating history.

## Cache and failure behavior

`DATA_DIR/birdnet-cache.sqlite3` is this application's own SQLite database. Schema-versioned
snapshots are isolated by origin and replaced transactionally. Only the current complete window
per origin is retained logically; this is not a long-term historical catalog or a secure-erasure
mechanism. No recordings, audio URLs, clip names, source credentials or raw API bodies are stored.

Requests use a configurable 10-second timeout (maximum 30), at most two retries for transport
errors/429/5xx (maximum three), at most 100 pages and 4 MiB per response. Redirects are rejected,
environment proxies are disabled and a cooperative 60-second sync deadline is checked between
requests and response chunks. An in-flight socket operation can run until its bounded timeout.
Errors do not echo upstream bodies or credentials.

If acquisition fails, an existing same-origin snapshot renders with **STALE CACHE** and its
original `as_of`. There is no synthetic fallback. With no valid cache, the command fails and
existing images remain untouched. Snapshots over an hour old, or over five minutes ahead of
the local clock, also display stale. The status file reports `fresh`/`stale`, source/fetch times,
version and totals. A successful stale fallback exits zero; consumers must inspect status.
Cache corruption or disk/render errors exit nonzero instead of hiding the failure.

All three plates render into temporary files before any existing image is replaced. Each final
file replacement is atomic; the three files plus status are not a single filesystem transaction.
Concurrent sync processes are not supported yet. No scheduler or device publishing is included.

## Live acceptance evidence

The validated snapshot was anchored at **2026-11-07 15:08:19 EST**:

- Rolling 24 hours: **27 sound events, 7 species**. A separate descending, 1,000-row API query
  matched the adapter's counts exactly for every scientific name.
- The latest three event IDs and timestamps matched `/detections/recent` after applying the
  same window/review rules. The actual deployed UI uses those detection/detail routes.
- Today's detection records and daily species analytics both totaled **27**. In this snapshot
  all rolling events happened today; this equality is incidental, not an assumption in code.
- All three final PNGs were 800×480, PNG mode `1`, independently decoded with ZXing, inspected
  at native size, and their contextual links verified as above.
- Live screenshots and aggregate validation JSON were delivered privately in the Codex chat.
  Production detection records, cache files and live screenshots are not committed as test data.

`ruff check .` and `pytest -q` exercise normal/empty/error paths entirely offline. Synthetic
MockTransport records cover pagination, exact boundaries, false positives, low-confidence
accepted events, DST folds/gaps, midnight, retries, limits, cache isolation/replacement,
stale fallback, offline CLI, contextual QR decoding and preservation of existing images.
The M1 pixel regression and M2 fixtures remain in the suite.

## Visual and product limits

- M3 selects the most frequently classified species in the window, with scientific-name ties.
  Recent means event recency and may show the same species twice. This is not M4's feature engine.
- Rarity is explicitly unassessed; a dash replaces its count. The live Field Guide is labeled
  **24h Species**, with window dates/counts and temporary rank numbers, not first-ever dates,
  permanent catalog IDs or conservation status.
- Activity shows six species and two recent events to fit readable names and full local times.
- Existing generic bird placeholders and the provisional house study remain. Native charts,
  typography and QR pixels are generated deterministically, without image-model calls.
- One short Fish Crow account was manually paraphrased from
  [Cornell's sounds account](https://www.allaboutbirds.org/guide/Fish_Crow/sounds), checked on
  2026-11-07. Other live species explicitly show that their account is not cached yet. No
  unsupported scientific fact is generated during refresh.
- Hardware/phone optical scanning and kitchen-distance readability still need physical review;
  software QR decoding and HTTP checks cannot establish those.
