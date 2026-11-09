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
- QR labeled `Detection Details`, centered above the code with a clear gap. M6 adds the owner's destination split: Backyard opens a
  species-specific learn-and-listen page; Activity and Field Guide open contextual BirdNET-Go
  pages. Validate species/audio identity, unavailable-audio copy and phone playback.
- Clear `last updated` / `data unavailable` status and stale display indicator.

## Source artwork

Historical drafts/mocks are **aspirational visual references**, not pixel-accurate blueprints;
manually reproduce content at native resolution. The owner accepted the standalone property
engraving from their supplied photo after window-count, placement and size corrections.
It is packaged under `assets/property-engraving.png`; its provenance and fallback are documented
in the assets README. Preserve the high-resolution master for native-size derivatives.

## Non-goals

No interactive controls or scrolling on TRMNL, no generative text in the rendered charts, no arbitrary third-party bird images without provenance, no changing existing HA automation behavior.
