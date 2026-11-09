# Seasonal garden engravings for E1003

The owner's November 9 request adds original nineteenth-century-style botanical linework to
reserved white space on the high-resolution dashboard. These are decorative plant studies,
not new BirdNET observations, an identified garden inventory, or an illustrated claim about
what the featured bird was perched on or eating. OG and E1004 rendering are unchanged.

| Local calendar season | Representative plant study |
| --- | --- |
| March–May | Azalea; alternate dogwood and viburnum flower studies |
| June–August | Crape myrtle/Musa basjoo; hydrangea/butterfly bush; Colocasia/canna |
| September–November | Crape myrtle/magnolia foliage and seed structures; dry hydrangea/fern |
| December–February | Southern magnolia/representative evergreen fern; Fatsia japonica |

The owner confirmed Southern magnolia (*Magnolia grandiflora*), *Musa basjoo* and *Fatsia japonica*,
plus the other listed plant groups. Exact species/cultivars of the remaining plants are not known;
the masters use representative forms such as flowering dogwood, bigleaf hydrangea and garden
azalea. Banana foliage was initially prompted as *Musa* spp. and subsequently identified by the
owner as *Musa basjoo*; no false species-specific review is claimed. Unknown ferns are represented
by an ordinary frond in autumn and a regional evergreen Christmas fern in winter, not asserted
to be the property's exact fern. The exploratory wax-myrtle/holly draft was discarded.

Studies alternate deterministically by local day within the selected season; they do not
regenerate or randomly change on refresh. The calendar follows the snapshot's date in its configured home timezone, including replays;
fixtures without a timestamp use their stated date. This approximates seasonal appearance,
not local frost dates or real-time phenology. We do not assume fall-blooming azalea cultivars,
draw summer crape myrtle flowers in November, or promise winter banana foliage.

## Placement and readability

- Latest Bird Heard: try the open margin below the unchanged full-size bird; try the top
  margin if the bottom is occupied. Skip decoration when both areas contain bird ink.
- Activity: a small botanical study in the open right side of the title area, above all
  chart columns and data. Never decorate empty chart cells.
- Field Guide: the open right end of the footer, clear of species rows and the Rare legend.

Every placement requires the whole destination and an eight-pixel clearance to be white.
Existing bird outlines, text, chart data, dividers, frames and QR codes are never overwritten.
The plant master is contained without distortion or cropping, then the page is quantized to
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

Nine selected raster masters were generated using the **built-in image_gen tool**, not an OpenRouter
bird illustration job. No private photo, BirdNET data or home audio was sent; the existing
Sunburst bird catalog is unchanged by this feature, and botanical generation does not debit
the shared OpenRouter ledger. No model identifier
was exposed by the built-in tool, so provenance does not label these as Sunburst.

Masters are committed in `src/backyard_birds/assets/botanicals/`; `provenance.json` records
the complete nine production prompts, owner inventory, assumptions, sources, generated/unreviewed status and
SHA-256 hashes. Their prompts require black-on-white copperplate contours, controlled hatching,
no labels, full specimens, and shallow horizontal composition suitable for e-ink. Artistic and
botanical review remain open; no human approval is fabricated.

Rendering loads only those bundled, hash-checked assets and never calls an image provider.
Missing/corrupt assets leave the original white space, with no placeholder text or substitute
season. Any later asset change requires a new hash/provenance record and visual review.
