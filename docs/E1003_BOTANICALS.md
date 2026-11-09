# Seasonal garden engravings for E1003

The owner's November 9 request adds original nineteenth-century-style botanical linework to
reserved white space on the high-resolution dashboard. These are decorative plant studies,
not new BirdNET observations or an identified garden inventory. The owner explicitly excluded
the **Backyard / Latest Bird Heard** screen: it requests no botanical decorations. Only E1003
Activity and Field Guide receive a single seasonal plant study. OG and E1004 are unchanged.

| Local calendar season | First single-plant focus | Alternative plans |
| --- | --- | --- |
| March–May | Flowering dogwood | Blooming azalea or viburnum |
| June–August | Flowering crape myrtle | Hydrangea/canna/butterfly-bush flowers; Musa basjoo, Colocasia or fern foliage |
| September–November | Crape myrtle with aging leaves and dry capsules | Magnolia seed cone or dried hydrangea head |
| December–February | Fatsia japonica evergreen foliage | Southern magnolia leaves or bare crape myrtle/capsules |

The owner confirmed Southern magnolia (*Magnolia grandiflora*), *Musa basjoo* and *Fatsia japonica*,
plus the other listed plant groups. Exact species/cultivars of the remaining plants are not known;
the masters use representative forms such as flowering dogwood, bigleaf hydrangea and garden
azalea. Banana foliage was initially prompted as *Musa* spp. and subsequently identified by the
owner as *Musa basjoo*; no false species-specific review is claimed. The unknown fern type remains
an alternative to identify before selecting a winter fern. The exploratory wax-myrtle/holly
and paired-specimen drafts were discarded.

The active first set contains one focus per season, one illustration per screen. The listed
alternatives are design plans, not a claim that all have accepted individual illustrations.
The initial paired miniatures were superseded by the owner's single-flora direction.
Studies do not regenerate or randomly change on refresh. The calendar follows the snapshot's date in its configured home timezone, including replays;
fixtures without a timestamp use their stated date. This approximates seasonal appearance,
not local frost dates or real-time phenology. We do not assume fall-blooming azalea cultivars,
draw summer crape myrtle flowers in November, or promise winter banana foliage.

## Placement and readability

- Backyard / Latest Bird Heard: no added botanical decoration.
- Activity: a small botanical study in the open right side of the title area, above all
  chart columns and data. Never decorate empty chart cells.
- Field Guide: above the table, beside the title and scope, aligned with the table's right edge.

Every placement requires the whole destination and an eight-pixel clearance to be white.
Existing bird outlines, text, chart data, dividers, frames and QR codes are never overwritten.
Blank paper is trimmed around the complete specimen; the plant is contained without distortion
and right-aligned with the chart/table content. The page is then quantized to
the normal sixteen allowed gray values. Small footer studies lose some fine hatching; they
are visual accents rather than a replacement for the large bird engraving.
Common plant names are typeset below each study in a small italic serif caption; **Musa basjoo**
and **Fatsia japonica** retain the owner's explicit names. Captions are deterministic Python
text, never generated lettering. Scientific identities and uncertainty remain in provenance.

## Sources and provenance

Primary references checked November 9, 2026:

- [Virginia Tech: Crape myrtle](https://www.pubs.ext.vt.edu/2901/2901-1040/2901-1040.html):
  summer flowering, autumn foliage and persistent woody capsules.
- [USDA: Southern magnolia](https://www.srs.fs.usda.gov/pubs/misc/ag_654/volume_2/magnolia/grandiflora.htm):
  evergreen leaves and fruit maturing September through late fall.
- [NC State: Ornamental banana](https://plants.ces.ncsu.edu/plants/musa-basjoo/):
  summer foliage reference; cold sensitivity depends on variety and growing conditions.
- [NC State: Dogwood](https://plants.ces.ncsu.edu/plants/cornus-florida/),
  [butterfly bush](https://plants.ces.ncsu.edu/plants/buddleja-davidii/),
  [fatsia](https://plants.ces.ncsu.edu/plants/fatsia-japonica/), and
  [Rutgers: Hydrangeas](https://extension.rutgers.edu/fs1152): seasonal study references.

Four selected single-plant raster masters were generated using the **built-in image_gen tool**, not an OpenRouter
bird illustration job. No private photo, BirdNET data or home audio was sent; the existing
Sunburst bird catalog is unchanged by this feature, and botanical generation does not debit
the shared OpenRouter ledger. No model identifier
was exposed by the built-in tool, so provenance does not label these as Sunburst.

Masters are committed in `src/backyard_birds/assets/botanicals/`; `provenance.json` records
the complete four production prompts, seasonal states, owner inventory, alternative plans,
assumptions, sources, generated/unreviewed status and
SHA-256 hashes. Their prompts require black-on-white copperplate contours, controlled hatching,
no labels, full specimens, and shallow horizontal composition suitable for e-ink. Artistic and
botanical review remain open; no human approval is fabricated.

Rendering loads only those bundled, hash-checked assets and never calls an image provider.
Missing/corrupt assets leave the original white space, with no placeholder text or substitute
season. Any later asset change requires a new hash/provenance record and visual review.
