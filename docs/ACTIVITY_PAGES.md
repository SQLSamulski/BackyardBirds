# Bird Activity continuation pages

Activity now shows **every species with sound events in the same rolling 24-hour window**,
six rows per page on both OG and E1003. This replaces the previous top-six-only chart.
Ordering stays descending by event count, with scientific-name ties. It is not latest-event
order. A Rare bird with just one sound event appears on a later page at its actual chart hour;
rarity does not remove it or change counts. Historical species with no events in this window
do not acquire artificial rows. Counts remain acoustic events, not individual birds.

The first heading remains **Bird Activity**. Further pages say **Bird Activity · continued**.
Every multi-page screen shows its page number, total pages and species range. The last page
can contain fewer than six rows; no smaller fonts or compressed chart cells are needed.
All pages use the same snapshot, clock-hour/date bands, Morning/Night summaries, legend,
recently-heard sidebar and BirdNET dashboard QR. E1003 retains its one seasonal plant study.
Its graphical legend shows five bordered swatches from white to black, labeled 0, 1, 2, 3
and 4+ sound events per hour, using the same gray values as the chart cells on every page.
Numbers are centered inside the swatches: black on the three lighter shades, white on the
two darker shades, preserving contrast without extra labels outside the scale.
Backyard, Field Guide and E1004 are unchanged. Empty data produces one normal empty page.

## Render and export

```powershell
python -m backyard_birds render --fixture fixtures/sample_collection.json --screen activity --activity-page 2 --output output/activity_2.png
python -m backyard_birds render --fixture fixtures/sample_collection.json --screen activity --activity-page 2 --profile seeed_e1003 --output output/e1003-activity_2.png
```

Page numbers are one-based; out-of-range pages are rejected before overwriting an output.
Page selection is only valid for Activity. Normal `sync` automatically writes all OG pages:
`backyard.png`, `activity.png`, `activity_2.png`, …, `field_guide.png`.

`status.json` includes every current image's hash, `activity_pages` and a `playlist` in that
order. Only consume entries in the completed current manifest. When fewer species need fewer
pages, previous continuation PNGs may remain on disk as old artifacts, but they are excluded
from the new manifest and playlist; never glob the directory to select current display pages.
As before, all PNGs are completed before replacements and the manifest is replaced last.
The multi-file replacement is not a filesystem transaction; consumers validate hashes and
wait/retry a read if an update is in progress rather than displaying a mixed snapshot.

`render-suite` still reports the seven base layouts in `images`. It additionally renders every
continuation on OG and E1003 in `additional_activity_images`, with page/profile/hash metadata.
`playlists` lists each profile's complete ordered set. E1003 continuations can use the existing
`export-seeed` command individually without changing pixels or introducing a new display mode.

## Delivery boundary

No BYOS/TRMNL device, server or playlist is configured by this change. The active device-first
commissioning plan is preserved; the owner's request resumes only this bounded renderer
feature. The upcoming M6A.5 adapter must consume the current manifest's dynamic playlist,
rather than assume three fixed files. The legacy optional cloud `publish-og` command still
supports its three explicitly configured base plugin instances; it does not automatically
create plugins or publish continuation pages. Do not claim physical pagination until the
chosen BYOS server's rotation is wired and verified. No hardware changes are needed to review
all pages locally now.

Tests cover empty/exact-six/partial/multiple pages, the one-event final species, unchanged
hour counts/order, page bounds, both native formats and QR targets, headings/page numbers,
CLI selection, suite playlists, and manifest removal of expired continuation entries.
