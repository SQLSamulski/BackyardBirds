# Engraved header refinement

The owner approved **Our Backyard Birds** as the new title and an engraved field-guide
visual direction. This first implementation pass changes only the shared top rail.

![Native sample header](previews/header.png)

The 800×108 header uses bundled OFL Crimson Text Bold for the title and summary figures,
the full italic subtitle, a centered provisional house study, thin statistic dividers,
using the full header height. Calendar date, AM/PM update time and timezone sit together beneath
the subtitle. Sample data and stale cached observations remain explicitly labeled.
Counts retain their meanings: rolling 24-hour sound events and species, and rare-at-home
species when assessed (otherwise a dash and “rarity unknown”).

The existing house study remains labeled and is not final personalized artwork. At 800×480
the full subtitle fits at 17px rather than the mock's larger apparent size. The observation
time remains visible alongside the calendar date. Main panels, bird artwork, charts,
and QR placement are unchanged. Generated dashboard art is not used as screen pixels.

Reproduce with `python -m backyard_birds render --fixture fixtures/sample_day.json
--output output/backyard.png` (one command). Offline cached-data rendering also supports
the new header on all three screens. Do not commit production cache data or live previews.

Validation: Ruff, full pytest suite, native 800×480 mode-1 previews and independent ZXing
QR decoding on all three layouts. Header coverage includes empty counts, unassessed rarity,
large counts, stale data and station-local date rollover.
