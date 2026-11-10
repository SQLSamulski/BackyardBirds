# Location-based notable species

Owner update, November 10: dashboard stars use BirdNET-Go's current local-date,
location-based species rating. Uncommon, Rare and Very rare get one star; Common and
Very common do not. The star indicates membership, not a rank. Backyard's featured bird
and Recently heard show the actual non-common category as text as well.

The shared Notable / 24h header counts distinct starred species observed in the rolling
24-hour snapshot, not events. Activity continuations and recent lists use the same set;
Field Guide can also mark historically registered species using today's local rating.
Historical recorded-day frequency is retained for selection/portrait behavior, but never
substitutes for missing regional ratings on dashboard screens.

Read-only species metadata is fetched once per distinct species per captured snapshot,
prioritizing current observations ahead of historical register entries. A shared 20-second
optional lookup budget bounds requests; partial results do not block observation rendering.
Accept only matching scientific names, current station-local date, location_based=true and
a recognized category. Persist validated ratings with the snapshot; stale snapshots hide
all indicators. No new confidence/repetition threshold is imposed on location categories.

If coverage of current species is incomplete, the header shows N+ for a known positive lower
bound, or an em dash when no positive count is known. Missing labels remain unavailable;
never display an exact zero for a failed lookup. Complete empty windows display zero.

The current runtime is a Windows Python foreground worker sending to Terminus on Unraid;
it is not an Unraid app service or a Windows startup task. Preserve its state directory,
original shared artwork ledger and managed playlist when restarting. Do not run two workers.
