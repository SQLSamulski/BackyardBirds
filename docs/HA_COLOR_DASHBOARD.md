# Home Assistant Birds dashboard

The Birds subview pairs the MQTT-backed Last Heard card with a 24-hour trend,
a species heatmap, and the latest first observations from the saved BirdNET-Go
record. The heatmap can show 24 hours, 3 days, or 7 days and groups narrower
time bins as space allows. Recent detections uses Home Assistant Activity.

## Install

1. Copy the JavaScript files in `ha/www/` to `/config/www/`. In **Settings →
   Dashboards → Resources**, register `/local/backyard-birds-card.js?v=3` and
   `/local/backyard-birds-first-observations.js?v=3` as JavaScript modules. Update
   the old Birds resource if present. The first-observations module imports the
   activity module at that exact URL. The activity card loads the bundled Plotly
   4.3.0 Cartesian build on demand. The upstream MIT license is included.
2. Replace every occurrence of `http://birdnet-go.example.invalid:8180`
   in `ha/dashboard.yaml` with the BirdNET-Go origin reachable from your
   home browser. Check the MQTT entity IDs. The photo and clip details use
   `image.backyard_bird_photo` and `sensor.backyard_bird_detection` when present.
   The detection sensor state is the numeric BirdNET-Go ID. Its attributes
   include `scientific_name`, `observed_at`, `confidence`, `rarity` and `has_clip`.
3. Append the Birds view to the existing Overview dashboard and configure its
   Back path to match the home view. Keep the existing visibility rules.
   The live layout uses card-mod to align the details and photo on wider
   screens and stacks them on small screens.
4. To reproduce the Christmas reveal, use
   `ha/overview-bird-chip.example.yaml` as an item in your Mushroom camera chip
   row. Replace the two user IDs and confirm the reveal time in Home Assistant's
   timezone. The owner can see it immediately. A dashboard visibility rule is
   a UI convenience.
5. To reproduce the phone alerts, adapt `ha/christmas-alerts.example.yaml` in
   the automation editor. Replace both Companion App actions and check the
   start time. Use a photo URL that both phones can open over HTTPS away from
   home. The relative Birds link opens through each phone's Home Assistant
   Companion App connection.

## Counts, rarity, and audio

The header and the charts read the same rolling windows and apply the same
rules as the e-ink pipeline. BirdNET-Go supplies the window clock, individual
detections and current location-based species ratings. Detections reviewed
as false positives are excluded. Rare counts distinct Rare and Very rare
species in the last 24 hours. Heatmap markers and First observations use the
same rating labels. Missing ratings are shown as unknown or a lower bound.

First observations orders species by their earliest saved detection. A link is
shown when a detection with the matching species and timestamp can be resolved.
The BirdNET-Go page can play the clip if the recording is still retained.
Last Heard plays its matching clip inline from the local BirdNET-Go server.

The browser needs to reach BirdNET-Go on the LAN and its API must allow the
Home Assistant origin. An HTTPS Home Assistant origin also needs an HTTPS
BirdNET-Go origin for browser requests and embedded audio. When BirdNET-Go
cannot be reached, the counts and charts label their available Activity
fallback or the last loaded BirdNET-Go data. Activity can omit repeated
reports while the species name stays the same. First observations needs
BirdNET-Go history. The optional summary export and FrameServer endpoint
continue to support their existing consumers.

## Verify and roll back

- Compare the header and heatmap against the e-ink dashboard at a common
  24-hour cutoff. Check both rarity markers, the range buttons, and zoom.
- Check the photo, timestamp, and inline audio on Last Heard. Open a first
  observation and check its date and playback.
- Check desktop and Companion App layout, the back arrow, the account reveal,
  and the notify actions with a safe test after configuring the destinations.
- To roll back, restore the saved Overview view and resource URLs. Remove
  the added resources only after confirming that no other view uses them.
