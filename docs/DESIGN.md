# Field-guide design specification v1

## Look

A personal scientific natural-history field guide on a white page: black ink engraving, restrained serif headings, crisp sans-serif data labels, strict grid/dividers, and subtle line art of the family's actual home.

**Do not create a Pokémon-themed UI.** The collector quality comes from catalog IDs, discoveries, recently heard, and backyard rarity, not game styling.

## Physical display

- TRMNL OG: exactly **800 x 480** pixels.
- Final output in Pillow PNG **mode 1** (not grayscale that only looks monochrome).
- White background and black marks. Fine dithering limited to photos/engraving texture; avoid noisy text/charts/QR.
- Readable from a kitchen countertop: prioritize ~16-22px primary copy, >=12-14px constrained secondary copy. Validate on hardware.
- Never wrap inside a word or a hyphenated species name. Reduce the font size to fit whole
  words before wrapping at spaces. Only pathological text beyond the readable floor is
  visibly ellipsized; do not spill over another panel or invent word breaks.
- Bird illustrations must show the entire animal, including bill, feet and tail tips, with
  a clear white margin. Fit proportionally without cropping; avoid headshot/bust compositions.
- Real contextual QR code, ideally >=110x110px plus sufficient white quiet zone; scanning is part of acceptance.
- Illustrations generally dominate, but not at the expense of the QR or labels.

## Three screens

The three dashboard layouts below apply to the default TRMNL OG and its planned high-resolution
E1003 counterpart. The E1004 has a separate portrait art composition, described below.

**Backyard:** the latest bird heard, with a dominant engraving/photo, common/scientific names,
last-heard time, concise field notes, recently heard and QR. The owner removed its activity chart
in M5 to enlarge the art. The portrait uses the most recent non-false-positive event by UTC
timestamp/event ID, not the most-heard species or historical feature suggestion.

**Activity:** all observed species, paginated six per screen, in a monochrome heatmap,
with **continued** headings and page/range labels on additional screens. Preserve descending
event counts with scientific-name ties; even a one-event species appears. See
[pagination and playlist contract](ACTIVITY_PAGES.md). The chart uses 14 local observation hours
(6 AM–7 PM), Morning (midnight–6 AM) and Night (8 PM–midnight). These retain every event
in the rolling 24-hour window.
Use uniform TRMNL12 names/data, separate names/totals/chart with rules, and label each hour
with its number and sun/moon guide. Night records are combined, never discarded. The QR opens
BirdNET-Go's main dashboard. See M2_LAYOUTS.md for the retained-history rationale and DST semantics.

The shared Recently heard panel uses native 12px names and AM/PM times, with a 20px serif
heading. Fit up to five complete groups by their actual one/two-line name height; do not
shrink below 12px or overlap the QR. Show distinct species in event order. Backyard excludes
its portrait species; Activity includes its latest species. Long wrapped names may reduce
the number of complete entries that fit. Activity's Morning/Night time-range legend sits
at the lower right beneath the chart.

Consecutive same-species detections are grouped into a time span with an acoustic-event
count (for example `5:21–5:24 PM ×6`). The list selects the most recent run per species;
it never combines runs separated by another species. Counts describe sound events, not
individual birds. All chart totals remain unchanged.
The portrait's Last heard now also shows its latest consecutive run's span/count without a
timezone abbreviation, preserving both dates across midnight. UTC instants and DST grouping
remain intact. Selection still follows the newest event. A reviewed,
confirmed and unexpired discovery after the established baseline changes the heading to
`First Observation`, with a fine double border outside the art plate. It means first in the
available backyard record, never a lifetime-first claim. Stale/unreviewed/expired/known birds
keep the ordinary heading and border; missing art retains the readable text composition.

**Field Guide:** a distinct species register with earliest available and latest record dates,
plus an independent daily species study and contextual QR. Date ordering does not imply rarity
or a lifetime first-ever discovery.

Discovery eligibility, approval and expiry remain tracked separately by the M4 history engine;
they do not override the owner's latest-bird portrait. Do not label a previously recorded bird
as first-ever after database resets or stale imports.

## Common elements

M5 typography refinement: all three pages use bundled TRMNL16 for body text and
TRMNL12 for compact metadata. Keep these pixel fonts at their native sizes; constrained
body copy may fall back from 16 to 12, never an interpolated size. Crimson Text remains
the title, heading, common-name and italic scientific-name face. Text stays undithered.
The Backyard field-note block starts higher to accommodate six 16px lines. Hardware
readability is still an acceptance gate; inspect the Latest bird heard preview first.

- Personal header `Our Backyard Birds`, bold Crimson Text title, full italic subtitle,
  accepted property engraving (208×104) and three separated summary columns using the full header height.
  Keep the calendar date, AM/PM update time and timezone together below the subtitle;
  explicitly mark stale/sample data.
  Summary species count covers the rolling 24 hours, not the calendar day.
- Contextual QR label centered above the code with a clear gap. M6 adds the owner's destination split: Backyard opens a
  species-specific learn-and-listen page; Activity and Field Guide open contextual BirdNET-Go
  pages. Validate species/audio identity, unavailable-audio copy and phone playback.
- Clear `last updated` / `data unavailable` status and stale display indicator.

The latest M5 labels are `Detection Details` on Backyard, `Go to Dashboard` on Activity,
and `Learn More` inside the full-height Species study panel on Field Guide. All retain
the same QR dimensions and quiet zone; label changes do not alter destinations. Recently
heard groups have sparse one-pixel dotted dividers, preserving native 1-bit output. Register
entries with low historical backyard frequency have a star and an inline `Rare` legend.
The header's `rare / 24h` card counts those historically rare species heard in the past 24 hours.
Register
rows use a 43px pitch, 20px common names and 14px italic scientific names for a clearer gap
before the next species. Backyard engravings default to Floyd–Steinberg and fit their full
subject more closely within 386×340, trimming only surrounding white paper with an 8px margin.

## E1004 portrait art plate (November 9 color refinement)

E1004 is an art piece, not a resized dashboard: **1200 × 1600 portrait**, using its six-color
palette. A dominant original natural-history illustration sits on a clean, generously spaced
page with a restrained lower inscription. Ground the composition in John James Audubon's
*Birds of America*: lifelike poses, fine linework, considered color and appropriate botanical
or habitat elements. Do not use, trace, crop, recolor or reproduce original plates. Accuracy of
anatomy, proportions, field marks, plumage and behavior takes priority over decorative drama;
use validated current species names rather than historical labels copied from the reference.

Use one species per plate. A reviewed composition may show representative individuals of that
species, but acoustic records do not establish the actual birds' sex, age, family or behavior.
Full bodies and identifying features must remain readable after native six-color conversion.
Keep a separately reviewed high-resolution art master; do not merely colorize/enlarge the OG PNG.

Use hand-colored copperplate linework and layered watercolor in the bird AND integrated,
botanically accurate vegetation. November coastal Virginia studies use plausible autumn
foliage/fruit, not spring blossoms. Preserve white paper without ivory tint or artificial grain.
Do not accept effectively monochrome isolated-twig artwork as the final E1004 direction.

The lower inscription contains only the common name, italic scientific name and a discreet
observation date. Typeset it in Python. No horizontal divider, account paragraph, time stamp,
Rare badge, technical preview label, dashboard statistics, charts, recent lists, house rail
or required navigation QR. Store review/sample status and richer notes in metadata/details,
outside the art plate. Rarity remains a selection priority rather than a visible badge.
Rotate eligible unique species from the rolling last 24 hours at
20-minute intervals by default (15 configurable), prioritizing rare observations within that
window. See [multi-display plan](MULTI_DISPLAY.md) and [Spectra color review](SPECTRA_COLOR.md)
for queue, fallback, export and acceptance requirements.

## Source artwork

Historical drafts/mocks are **aspirational visual references**, not pixel-accurate blueprints;
manually reproduce content at native resolution. The owner accepted the standalone property
engraving from their supplied photo after window-count, placement and size corrections.
It is packaged under `assets/property-engraving.png`; its provenance and fallback are documented
in the assets README. Preserve the high-resolution master for native-size derivatives.

## Non-goals

No interactive controls or scrolling on TRMNL, no generative text in the rendered charts, no arbitrary third-party bird images without provenance, no changing existing HA automation behavior.
