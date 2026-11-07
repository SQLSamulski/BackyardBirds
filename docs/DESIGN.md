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

**Backyard:** featured species engraving/photo, common/scientific names, 1-2 interesting scientifically sound sentences, recently heard, 24h trend, rare find, QR.

**Activity:** 24 hourly bins and top 6-8 species in a monochrome heatmap, accurate label/legend and timestamp, compact recent birds, QR.

**Field Guide:** featured rarity or confirmed first discovery, small catalog context (seen/heard history), interesting fact and illustration, more discoveries, QR.

A first-ever discovery is featured for a configured duration if confidence/confirmation thresholds are satisfied. Do not label a previously recorded bird as first-ever after database resets or stale imports.

## Common elements

- Personal header `Brittany's Backyard Birds`, house sketch, update timestamp with timezone.
- QR always labeled `Know more`; opens relevant detection on home Wi-Fi.
- Clear `last updated` / `data unavailable` status and stale display indicator.

## Source artwork

Historical drafts/mocks are **aspirational visual references**, not pixel-accurate blueprints; manually reproduce content at native resolution. The actual house photo has been supplied in project conversation and the eventual approved line drawing should be committed under `assets/house/` when available.

## Non-goals

No interactive controls or scrolling on TRMNL, no generative text in the rendered charts, no arbitrary third-party bird images without provenance, no changing existing HA automation behavior.
