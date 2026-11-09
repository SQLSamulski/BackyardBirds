# Recently Heard and Detection Details layout

Backyard Recently Heard shows the **next three distinct species** heard in the current rolling
24-hour window, excluding the species in the main latest-bird portrait. Each entry uses that
species' most recent acoustic event, displayed with time and AM/PM only. These are sound events,
not visual sightings. The main portrait, last-heard stamp and species QR still follow the latest
event; filtering the sidebar does not change them.

The search uses all current-window events, not only the latest three. Repeated events of the
featured species and duplicate older species are skipped. More than five events do not shrink
the font or grow the list: keep the three-entry capacity and readable name/time typography.
Fewer eligible species produce fewer entries. A featured-only window says “No earlier species
heard”; an empty window retains “No recent detections”. Activity retains event ordering and
also uses the compact three-entry layout. Both recent headings match the 20px serif
“Latest bird heard” heading. Times sit immediately beneath the wrapped name, rather than
after a fixed two-line name slot, keeping each name/time pair visually grouped.

The **Detection Details** heading is centered using its rendered ink bounds on the QR's x=708
center. The QR panel begins at y=320; heading top is y=326 and QR top is y=354, leaving at least
10 clear pixels between heading ink and the code's white quiet zone. QR pixels, integer scale,
quiet zone and contextual destination remain unchanged on all screens.

Offline tests cover repeated-feature histories longer than five events, unique older species,
empty/featured-only/single-other histories, unchanged latest identity/time/QR/counts, centered
heading ink and independent QR decoding. The synthetic Backyard preview intentionally reflects
the new sidebar and centered heading. Live cached previews remain outside Git.
