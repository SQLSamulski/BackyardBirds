# Engraved header refinement

The owner approved **Our Backyard Birds** as the new title and an engraved field-guide
visual direction. This first implementation pass changes only the shared top rail.

![Native sample header](previews/header.png)

The 800×108 header uses bundled OFL Crimson Text Bold for the title and summary figures,
the full italic subtitle, a centered owner-accepted property engraving and thin statistic dividers,
using the full header height. Calendar date, AM/PM update time and timezone sit together beneath
the subtitle. Sample data and stale cached observations remain explicitly labeled.
Counts retain their meanings: rolling 24-hour sound events and species, and rare-at-home
species when assessed (otherwise a dash and “rarity unknown”).

The owner accepted the standalone property drawing after correcting the far-left windows and
matching all window/shutter dimensions. Its full-resolution master is packaged as
`assets/property-engraving.png`. The native drawing is now **208×104**, up from the reviewed
192×100 preview: about 8% wider. It uses the full rail height without a study caption. The title
is 42px to preserve a clear gap before the expanded drawing. A missing/corrupt master falls back
to the labeled provisional study, then to the explicit house-art placeholder. See the
[asset provenance](../src/backyard_birds/assets/README.md).

At 800×480
the full subtitle fits at 17px rather than the mock's larger apparent size. The observation
time remains visible alongside the calendar date. Main panels, bird artwork, charts,
and QR placement are unchanged. Generated dashboard art is not used as screen pixels.

Reproduce with `python -m backyard_birds render --fixture fixtures/sample_day.json
--output output/backyard.png` (one command). Offline cached-data rendering also supports
the new header on all three screens. Do not commit production cache data or live previews.

Validation: Ruff, full pytest suite, native 800×480 mode-1 previews and independent ZXing
QR decoding on all three layouts. Header coverage includes empty counts, unassessed rarity,
large counts, stale data and station-local date rollover.
