# Field-guide design specification v1

## Look

A personal scientific natural-history field guide on a white page: black ink engraving, restrained serif headings, crisp sans-serif data labels, strict grid/dividers, and subtle line art of the family's actual home.

**Do not create a Pokémon-themed UI.** The collector quality comes from catalog IDs, discoveries, recently heard, and backyard rarity, not game styling.

## Physical display

- TRMNL OG: exactly **800 x 480** pixels.
- Final output in Pillow PNG **mode 1** (not grayscale that only looks monochrome).
- White background and black marks. Fine dithering limited to photos/engraving texture; avoid noisy text/charts/QR.
- Readable from a kitchen countertop: prioritize ~16-22px primary copy, >=12-14px constrained secondary copy. Validate on hardware.
- Real contextual QR code, ideally >=110x110px plus sufficient white quiet zone; scanning is part of acceptance.
- Illustrations generally dominate, but not at the expense of the QR or labels.

## Three screens

The three dashboard layouts below apply to the default TRMNL OG and its planned high-resolution
E1003 counterpart. The E1004 has a separate portrait art composition, described below.

**Backyard:** the latest bird heard, with a dominant engraving/photo, common/scientific names,
last-heard time, concise field notes, recently heard and QR. The owner removed its activity chart
in M5 to enlarge the art. The portrait uses the most recent non-false-positive event by UTC
timestamp/event ID, not the most-heard species or historical feature suggestion.

**Activity:** 24 hourly bins and top 6-8 species in a monochrome heatmap, accurate label/legend and timestamp, compact recent birds, QR.

**Field Guide:** a distinct species register with earliest available and latest record dates,
plus an independent daily species study and contextual QR. Date ordering does not imply rarity
or a lifetime first-ever discovery.

Discovery eligibility, approval and expiry remain tracked separately by the M4 history engine;
they do not override the owner's latest-bird portrait. Do not label a previously recorded bird
as first-ever after database resets or stale imports.

## Common elements

- Personal header `Our Backyard Birds`, bold Crimson Text title, full italic subtitle,
  accepted property engraving (208×104) and three separated summary columns using the full header height.
  Keep the calendar date, AM/PM update time and timezone together below the subtitle;
  explicitly mark stale/sample data.
  Summary species count covers the rolling 24 hours, not the calendar day.
- QR always labeled `Know more`. M6 adds the owner's destination split: Backyard opens a
  species-specific learn-and-listen page; Activity and Field Guide open contextual BirdNET-Go
  pages. Validate species/audio identity, unavailable-audio copy and phone playback.
- Clear `last updated` / `data unavailable` status and stale display indicator.

## Planned E1004 portrait art plate

E1004 is an art piece, not a resized dashboard: **1200 × 1600 portrait**, using its six-color
palette. A dominant original natural-history illustration sits on a clean, generously spaced
page with a reserved lower caption band. Ground the composition in John James Audubon's
*Birds of America*: lifelike poses, fine linework, considered color and appropriate botanical
or habitat elements. Do not use, trace, crop, recolor or reproduce original plates. Accuracy of
anatomy, proportions, field marks, plumage and behavior takes priority over decorative drama;
use validated current species names rather than historical labels copied from the reference.

Use one species per plate. A reviewed composition may show representative individuals of that
species, but acoustic records do not establish the actual birds' sex, age, family or behavior.
Full bodies and identifying features must remain readable after native six-color conversion.
Keep a separately reviewed high-resolution art master; do not merely colorize/enlarge the OG PNG.

The bottom caption contains the common name, italic scientific name, a concise sourced account
and an actual local observation date/time in AM/PM; a subtle **Rare** star may highlight local
historical rarity. Any counts are sound events, not individual birds. Typeset this information
in Python, separate from the image. Omit dashboard statistics, charts, recent lists, house rail
and required navigation QR. Rotate eligible unique species from the rolling last 24 hours at
20-minute intervals by default (15 configurable), prioritizing rare observations within that
window. See [multi-display plan](MULTI_DISPLAY.md) for queue, fallback and acceptance requirements.

## Source artwork

Historical drafts/mocks are **aspirational visual references**, not pixel-accurate blueprints;
manually reproduce content at native resolution. The owner accepted the standalone property
engraving from their supplied photo after window-count, placement and size corrections.
It is packaged under `assets/property-engraving.png`; its provenance and fallback are documented
in the assets README. Preserve the high-resolution master for native-size derivatives.

## Non-goals

No interactive controls or scrolling on TRMNL, no generative text in the rendered charts, no arbitrary third-party bird images without provenance, no changing existing HA automation behavior.
