# Recently Heard and Know More layout

Backyard Recently Heard shows the **next two distinct species** heard in the current rolling
24-hour window, excluding the species in the main latest-bird portrait. Each entry uses that
species' most recent acoustic event, displayed with time and AM/PM only. These are sound events,
not visual sightings. The main portrait, last-heard stamp and species QR still follow the latest
event; filtering the sidebar does not change them.

The search uses all current-window events, not only the latest three. Repeated events of the
featured species and duplicate older species are skipped. More than five events do not shrink
the font or grow the list: keep the two-entry capacity and existing readable typography.
Fewer eligible species produce fewer entries. A featured-only window says “No earlier species
heard”; an empty window retains “No recent detections”. Activity's recent list is unchanged.

The Know More heading is centered using its rendered ink bounds on the QR's x=708 center.
QR pixels, integer scale, quiet zone and contextual destination remain unchanged on all screens.

Offline tests cover repeated-feature histories longer than five events, unique older species,
empty/featured-only/single-other histories, unchanged latest identity/time/QR/counts, centered
heading ink and independent QR decoding. The synthetic Backyard preview intentionally reflects
the new sidebar and centered heading. Live cached previews remain outside Git.
