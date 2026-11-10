# M2 — offline Activity and Field Guide

The previews below now include the owner's later presentation revisions: AM/PM clocks and
a distinct species-register Field Guide. See [the current reader-language and source notes](SPECIES_ACCOUNTS.md).
The original M2 implementation descriptions below are historical; fixture contracts remain valid.

M2 adds the two remaining layouts using Pillow, shared header/QR components and explicitly synthetic data. Every final image is an 800 × 480 mode-`1` PNG. No BirdNET-Go, MQTT, Home Assistant, OpenRouter, TRMNL or Unraid connection is made.

## Run and inspect

With Python 3.12+ and an activated virtual environment, from the repository root:

```sh
python -m pip install -e ".[dev]"
ruff check .
pytest -q
python -m backyard_birds render --screen backyard --fixture fixtures/sample_collection.json --output output/backyard.png
python -m backyard_birds render --screen activity --fixture fixtures/sample_collection.json --output output/activity.png
python -m backyard_birds render --screen field_guide --fixture fixtures/sample_collection.json --output output/field-guide.png
```

View each image at 100%, with no enlargement, before judging native readability.

### Backyard with timestamped M2 sample data

![800 × 480 Backyard](previews/m2-backyard.png)

### Activity

![800 × 480 Activity](previews/activity.png)

All observed species are now [paginated six per screen](ACTIVITY_PAGES.md), ranked by supplied
24-hour sound-event counts with scientific name as a stable tie breaker. Additional screens
say **continued** and identify their page and species range. Even a one-event species is
included. M5 refinements show 14 local clock hours (6 AM through 7 PM), plus a
Morning column for midnight–6 AM and Night for 8 PM–midnight. Every record in the rolling
24-hour window remains represented; Sum includes both summaries. Each hourly column has
its own number and sun/moon guide icon.
Date bands above those icons identify **Today** and **Yesterday**, so later clock hours
cannot be mistaken for future detections. `*` marks the partial cutoff hour or a summary
column covering multiple calendar dates; the range caption explains it. `Yest.` is used
only when a lone narrow summary cannot fit the full word. A dash marks a clock hour absent
from the actual window during a DST transition. Counts and the rolling 24-hour window are
unchanged. Date coverage follows UTC instants, including minute offsets and DST, rather
than guessing from hour numbers alone.
Sun denotes 6 AM–6 PM as a visual convention, not computed sunrise/sunset. Bird names, totals
and axis numbers all use native TRMNL12. Dividers separate names, sums and cells. The QR opens
BirdNET-Go's main `/ui/dashboard` page. The chart explicitly says how many species are shown.

The owner-requested history check on November 8, 2026 found 15,080 retained events, with 99.1%
of the past 30 days' 4,182 events between 6 AM and 8 PM. The median last record on completed
recorded days in that period was 6:27 PM. Overnight owl classifications justify retaining the
Morning/Night summaries rather than dropping records. These describe retained observations, not proof
of continuous detector uptime or independently confirmed bird presence; review seasonally.

Live clock-hour counts use actual event timestamps, independent of refresh minutes. The
original rolling UTC bins remain intact for normalization and header totals. At DST fall-back,
both occurrences of a local hour are combined; spring-forward's missing hour has zero events.
Whole-hour synthetic fixture bins are regrouped by their local start hour for offline previews.

Blank, one-dot, two-dot, striped and solid cells represent **0, 1, 2, 3 and 4+ events per bin**. These are absolute count levels shared by every species, rather than per-row normalization or gray shades. The legend is part of the image. Missing per-species data is reported explicitly; it is not reconstructed from aggregate counts.

### Field Guide

![800 × 480 Field Guide](previews/field-guide.png)

The fixture explicitly features Yellow-bellied Sapsucker, with an interesting fact, its supplied backyard-history context, recorded-since and last-recorded dates, and history sound-event count. Four catalog entries include common/scientific names and synthetic IDs. The lower strip shows up to three records ordered by their supplied recorded-since date; the catalog counter makes its four-entry limit visible.

All dates, counts and catalog IDs are synthetic display inputs. `Recorded since` is supplied history metadata, **not a confirmed first-ever discovery**. The renderer does not classify rarity or infer discoveries from incomplete data; those rules belong to M4. With no catalog history it shows an empty state and the existing featured bird account, without inventing dates. Without an explicit guide feature, it uses the catalog entry matching the Backyard feature when available.

## Fixture extension

`fixtures/sample_day.json` remains the M1 input. Its Backyard output is checked pixel-for-pixel
against the current editorial preview, intentionally refreshed for the requested language changes.
`fixtures/sample_collection.json` adds:

| Field | Contract |
| --- | --- |
| `as_of` | Offset-aware window-end instant; its local date matches `date`. |
| `bin_starts` | Exactly 24 offset-aware starts, one UTC hour apart, ending immediately before `as_of`. Supply both timing fields together. |
| `activity_species` | Common/scientific names and 24 nonnegative integer `hourly_detections` per species. Scientific names are unique. Every column sums to the aggregate, and the number of positive-total species matches `species_24h`. An omitted field is missing data; an explicit empty array is valid only for an empty aggregate. |
| `qr_targets.activity` | Required HTTP(S) example URL for the Activity screen. The original M1 fixture lacks this context, so Activity requests with that fixture fail clearly before touching an existing output file. |
| `catalog` | Unique `catalog_id` and scientific name per entry; common name, ordered ISO `recorded_since`/`last_recorded` dates not later than the sample date, nonnegative integer `sound_events`, `fact`, backyard `context`, and contextual `qr_target`. |
| `guide_feature` | Optional scientific name identifying a supplied catalog entry. This pins sample presentation without introducing a selection engine. |

The M2 window ends at **2026-11-07 11:00 EST**. Counts were deliberately authored for UI development; they are not a production dump. The per-species matrix agrees with the 131-event aggregate. Catalog history totals cover a different period and are labeled accordingly.

Times are normalized to UTC for fixture validation and column order, then converted to `America/New_York` for display. A fall-back repeated local hour remains two distinct columns; a spring-forward missing clock hour is not invented. Tests cover both transitions. M2 validates and displays supplied bins; live event acquisition and rolling-window aggregation are later work.

## Shared components and artwork

`components.py` owns the common title, house study, statistics, visible sample/update information and the fixed QR card. The original M1 plate geometry remains unchanged. Timestamped fixtures show their supplied update instant and label QR targets as examples. The Backyard footer only says “sample date only” when no instant is provided.

The house is the existing provisional study; bird artwork remains the explicitly labeled generic schematic. No species engraving is taken from the mockups or automatically approved. Decorative thumbnail birds and the full illustration catalog remain in M5. Font assets are bundled and licensed as in M1.

The shared font loader explicitly chooses Pillow's BASIC layout engine, matching the approved Windows M1 rendering. Pillow otherwise chooses Raqm when available, which changed glyph spacing on Linux CI and failed the strict M1 pixel regression. The comparison remains exact; the renderer now chooses the same engine on both platforms. This English-language project does not depend on complex-script shaping. See [Pillow's layout-engine documentation](https://pillow.readthedocs.io/en/stable/reference/ImageFont.html).

## QR and validation

Each screen encodes a different, contextual fixture URL: Backyard's Northern Flicker detection, Activity's example activity page, and Field Guide's featured Sapsucker detection. None is claimed as a verified BirdNET-Go route. These `example.invalid` destinations deliberately do not resolve.

Tests decode each **finished PNG** with the independent ZXing reader and compare its payload. They also verify the unmodified QR pixels and quiet zone in the final composite, exact PNG dimensions/mode, deterministic bytes, offline CLI execution, field validation, ranking, monochrome level distinction, complete sample text and text bounds (allowing up to two pixels of serif optical overhang within the gutters), empty/missing data, pathological names, and UTC/DST column integrity.

Local validation: `ruff check .` passes and `pytest -q` passes **57 tests**. All three sample previews were inspected at native size. Hardware legibility, physical phone scanning and live destinations remain acceptance checks; M3 does not start automatically.

## Visual compromises

- Six heatmap rows allow readable names, totals, a 24-column grid and the full QR card. Longer constrained names wrap at a minimum of 14 px.
- The heatmap uses discrete patterns instead of the mock's gray gradients; the Field Guide uses four catalog entries without decorative thumbnails.
- The QR keeps integer scaling, at least three pixels per module and a four-module quiet zone. The short Activity example URL produces a smaller code than the longer detection URLs; every sample code is at least 110 pixels square.
- The layouts preserve white space and readable copy rather than copying the high-resolution mocks pixel-for-pixel. Real-device review remains necessary.

## Files in the M2 change

`src/backyard_birds/{activity,field_guide,components,fixture,renderer,typography,__main__}.py`, `fixtures/sample_collection.json`, `tests/test_collection.py`, updates to `tests/test_renderer.py`, this document, `README.md`, `docs/ROADMAP.md`, and `docs/previews/{m2-backyard,activity,field-guide}.png`. No new runtime dependencies or deployment settings are introduced.
