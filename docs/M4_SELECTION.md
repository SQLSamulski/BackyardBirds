# M4: History and selection

The owner's M5 update makes Backyard a large **Latest bird heard** portrait without its former
activity chart. The history engine still evaluates the rules below, but its feature suggestion
no longer overrides the latest event's bird, artwork, field notes or QR. See [M5](ILLUSTRATIONS.md).

The owner-requested presentation update uses **New to our records** for the discovery highlight,
AM/PM screen clocks and a distinct species register. The internal selection rules below are
unchanged; [reader language and sourced species notes](SPECIES_ACCOUNTS.md) explain the new page.

M4 selects a stable featured species, assesses uncommon-at-home detections, and supports reviewed
record discoveries. It does not change BirdNET-Go, MQTT, Home Assistant, artwork generation,
TRMNL publishing or deployment. M5 has not started.

## Run and review

```bash
python -m backyard_birds sync --base-url http://192.168.1.249:8180 --data-dir data --output-dir output/live
python -m backyard_birds selection-status --base-url http://192.168.1.249:8180 --data-dir data
```

The first successful history import seeds a baseline and stable species IDs. **Nothing already
in the retained history becomes a new discovery**, including older low-confidence records.
`selection-status` is offline and lists pending candidates, confirmation timestamps and approval
state. After reviewing the underlying BirdNET event evidence, approve a confirmed candidate:

```bash
python -m backyard_birds approve-discovery "Colaptes auratus" --base-url http://192.168.1.249:8180 --data-dir data
python -m backyard_birds sync --base-url http://192.168.1.249:8180 --data-dir data --output-dir output/live
```

Approval writes only this application's local state. It is not a BirdNET-Go verification edit.
It requires continuous history, a confirmed/unexpired candidate and a source snapshot no more
than an hour old. It does not extend the discovery timer. No production candidate was approved
during implementation; all highlight/approval examples were tested with synthetic data.

To override defaults, copy/edit [the policy example](../config/selection_policy.example.json) and
pass `sync --selection-policy path/to/policy.json`. Unknown keys and invalid bounds fail closed.
Changing policy or timezone disables novelty until a deliberate baseline reset, which seeds all
currently retained species and preserves previously known IDs:

```bash
python -m backyard_birds sync --base-url http://192.168.1.249:8180 --data-dir data --output-dir output/live --reset-selection-baseline
```

Use the same policy override on later syncs. Do not delete state to manufacture discoveries.

## Policy and precedence

### Displayed rarity

The header's **Rare · 24h** counts distinct historically rare-at-home species with a
qualifying detection in the rolling last 24 hours. Activity uses this exact same set for
stars beside species names, including continued pages; a single qualifying current event
is sufficient. This does not require a first observation. Field Guide stars describe the
retained historical record rather than just today's detections.

Latest Bird Heard also shows **BirdNET rarity** below the scientific name. This separate
rating comes directly from BirdNET-Go's location-based `/api/v2/species` response for the
current local date. Its labels include Very rare; they are not inferred from recording
gaps or our backyard-frequency threshold. Only that rating is cached, not coordinates or
the full response. Failed, unknown, mismatched-date or non-location-based responses show
unavailable; stale snapshots do not assert a current rating. Existing caches remain readable.

A return after 98 days can be rare without being a first observation. An absence alone
does not manufacture a first-observation highlight or change the rarity threshold.

| Setting | Default | Meaning |
| --- | --- | --- |
| `confidence` | 0.85 | Minimum model confidence for discovery/feature confirmation |
| `confirmations` | 3 | Required discovery/feature events (2–20 configurable) |
| `uncommon_confidence` | 0.75 | Minimum confidence for current and historical uncommon evidence |
| `uncommon_confirmations` | 2 | Required distinct uncommon events (2–20 configurable) |
| `separation_seconds` | 60 | Minimum elapsed time between confirmation events |
| `confirmation_minutes` | 30 | Maximum span of a confirmation group |
| `discovery_hours` | 24 | Highlight lifetime from the initial confirmation |
| `hold_minutes` | 60 | Hold an eligible feature within the same priority tier |
| `rarity_days` | 30 | Elapsed-day reference period preceding the rolling window |
| `minimum_active_days` | 14 | Required distinct local dates with qualifying activity |
| `uncommon_fraction` | 0.10 | Maximum species-active / all-active local-date fraction |
| `maximum_gap_hours` | 24 | Maximum interval between successful history snapshots |

Feature precedence is:

1. Approved, currently confirmed and unexpired **New in this record** candidate.
2. Confirmed species **Uncommon here** relative to the reference record.
3. Most-heard confirmation-qualified species in the rolling 24 hours.
4. Most-heard remaining model-classified species, without claiming confirmation or discovery.

Counts break ties by scientific name. Discovery priority uses latest initial confirmation, then
scientific name. A same-tier feature remains selected for the hold duration while it is still
eligible; higher priority overrides immediately. Discovery expiry is fixed to initial evidence,
not repeated polling, approval or new detections. Cached rendering also checks wall-clock expiry.

Recently heard remains individual acoustic events, ordered by UTC timestamp and event ID. Seeing
one species twice is intentional. Polling the same ID cannot become repeated confirmation, and
closely overlapping clips do not satisfy the elapsed separation rule. These are model detections,
not distinct birds, confirmed physical visits or a substitute for human identification.

## Honest discovery semantics

**New in this record** means absent from all history known to this companion before a newly
observed species arrived after its baseline. It requires the repeated evidence and local approval
above. The API can only establish retained history: it cannot prove that a bird has never visited
the yard or was never detected in a deleted/older database. M4 therefore implements the first-ever
safeguards without printing an unsupported lifetime “first-ever” claim.

Every known species keeps a permanent source-local catalog ID, even if records are later removed.
An old species cannot be rediscovered after a reset, an exclusion or a rebaseline. First imports,
late/backfilled records, isolated low-confidence events and stale data do not create celebrations.
If a candidate's first event changes or older evidence is imported, approval is invalidated.
Retracted confirmation evidence makes the candidate ineligible. IDs are assigned deterministically
in scientific-name order at initial import and appended for later species, not numbered by rarity.

## Uncommon at home

The reference interval is `[as_of - 24h - rarity_days, as_of - 24h)`, avoiding the current window.
At the owner's request, uncommon classification uses a gentler evidence threshold: two events
at confidence >=75%, separated by at least 60 seconds within 30 minutes in the current window.
Historical active dates use the same 75% confidence floor. Discovery confirmation remains three
events at >=85%; manual discovery approval remains required. A single event, overlapping clips,
or repeated polling of one detection cannot qualify as uncommon.

It must be covered by retained history and contain at least 14 local dates with qualifying activity.
A currently confirmed species is uncommon when its qualifying active-date fraction is at most 10%.
The denominator is **dates with qualifying sounds**, not assumed recorder uptime. An elapsed-day
interval can touch 31 local dates; quiet days and DST do not imply missing or fabricated events.
All arithmetic uses UTC instants; dates and display times use `America/New_York` by default.

This describes frequency in the backyard's retained acoustic record, not ecological abundance,
threat status, a conservation designation or global rarity. Inadequate/discontinuous history
shows a dash and **Rarity not assessed**, rather than a misleading zero.

Changing only `uncommon_confidence` or `uncommon_confirmations` recalculates uncommon evidence
on the next successful sync without resetting the discovery baseline, known IDs or approvals.
Legacy stored policies without these fields remain readable. Other policy/timezone changes retain
the existing continuity safeguards and require deliberate rebaselining. Cached renders retain
their snapshot's result until sync; they do not invent a revised historical assessment offline.

## Acquisition, continuity and storage

The installed/pinned v20261031 handler supports all-record enumeration using
`GET /api/v2/detections?sortBy=date_asc&numResults=1000&offset=...` without calendar filters.
This was checked against the installed instance and
[pinned handler](https://github.com/tphakala/birdnet-go/blob/20261031/internal/api/v2/detections/detections.go).
The existing bounded pagination, schema, duplicate, explicit-false-positive and timestamp checks
apply. `sync --page-size` accepts 1–1000; at most 100 pages, 4 MiB per response and the cooperative
60-second deadline remain. A growing history exceeding those bounds degrades safely instead of
silently treating a partial import as complete. Incremental history optimization belongs to later
operational hardening.

Each successful history enumeration recalculates aggregates from retained records, reflecting
review edits/removals. It stores aggregate catalog dates/counts, IDs/tombstones, two continuity
anchors, candidates, approvals and selection in source-isolated `selection.sqlite3`. The ordinary
rolling cache stays in `birdnet-cache.sqlite3`. Full production responses and historical event
dumps are not persisted or committed; only minimal records used during the fetch are held in RAM.

The prior earliest and latest retained event fingerprints must still match. Missing/reused anchors,
a policy/timezone change or an observation gap over 24 hours latches continuity off. A backwards
source clock fails without advancing state. A stale regressed source cannot replace a newer cached
snapshot. An explicit rebaseline restores continuity but preserves all known species and suppresses
initial-import discoveries. Anchors are conservative safeguards, not a database-generation ID:
the upstream API does not expose one and cannot prove transactional history across pages.

When full history fails but a rolling query succeeds, fresh counts/recent events remain available
with selection unavailable and rarity unassessed. When the source fails entirely, the cached image
data is labeled stale, discovery copy is removed and history/approval state is not advanced.
`status.json` reports selection availability, history continuity and rarity assessment as well as
the M3 freshness/count fields. Offline rendering uses a decision only when its origin, timezone
and snapshot clock match. Both databases and all three PNGs are separate transactions/files;
one sync process at a time remains required.

## Screens and validation

The Field Guide now uses retained API history, stable IDs, earliest retained dates, last dates and
historical event counts. This catalog includes model-classified non-false-positive source records;
catalog inclusion alone does not imply a reviewed discovery. The Backyard shows two recent events
when its uncommon section is assessed, preserving space for a full species name. Activity still
shows six species and two recent events. All screens retain contextual QR codes and clear art
placeholders. Fact coverage remains partial from M3.

Live acceptance on 2026-11-07 imported **14,955 retained sound events across 51 species**, with
history starting 2026-08-03. All per-species historical totals matched `/analytics/species/summary`.
A second sync preserved IDs/continuity, with no discovery candidates manufactured from existing
history. The 15:33:34 EST snapshot contained **29 rolling events across 7 species**, matching an
independent calendar-range query and recent-event list. Sufficient history was present, but no
current species met the uncommon rule. All three native 800×480 mode-1 PNGs decoded with ZXing;
UI routes and featured API detail resources returned valid results. Private previews and aggregate
validation were delivered in the chat; production cache files and screenshots are not committed.

Offline tests cover baseline imports, low confidence, overlapping clips, duplicate polling, late
imports, retracted evidence, reset/reused IDs, gaps, state isolation, stable IDs, policy changes,
manual approval, expiry including cache rendering, feature holds, sparse rarity evidence, empty
data, stale failure/recovery, full-history degradation, native layout bounds/QRs and DST folds/gaps.
M1 pixel regression and M2/M3 tests remain supported. Hardware readability and optical phone
scanning still require physical review.

## Historical Field Guide flags

Field Guide stars now use all retained history, separately from current-window feature rules
above. For each species, store its qualifying local recorded dates and
whether that count is at most `uncommon_fraction` of all qualifying recorded dates. Use the
existing confidence floor, minimum active dates and minimum history span. At least one
qualifying species record is required; a historical frequency description does not require
today's repeated confirmation and does not independently confirm a species identification.
The header's **rare / 24h** count is the number of historically rare species with any qualifying
detection in the current 24-hour window, not the old repeated-burst feature count.
Persist per-entry `historical_uncommon` (true/false/null) and `recorded_days`; old states without
these fields remain readable but unmarked until fresh history is assessed. Stale/discontinuous
or insufficient history never supplies a positive historical flag. See SPECIES_ACCOUNTS.md.

Latest bird heard now shows its newest consecutive run's span/count. A first-observation
heading/double frame requires that same latest species to have an eligible, manually approved,
confirmed discovery after the baseline, before expiry, with fresh continuous history. Known
species seeded on first import do not become first observations. This presentation never
changes discovery approval, creates a lifetime-first claim, or replaces newest-event selection.
