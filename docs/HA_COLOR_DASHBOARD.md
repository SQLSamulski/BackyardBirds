# Home Assistant color field guide

The Birds dashboard shows Last Heard, 24-hour activity, a species heatmap,
Recently Heard, and statistics. The custom card reads the Home Assistant
Activity feed for the Backyard MQTT entities through the signed-in HA session.

## Install

1. Confirm that the Backyard MQTT device has common-name and scientific-name
   sensors and that their records appear in Home Assistant Activity.
2. Copy `ha/www/backyard-birds-card.js` to `/config/www/backyard-birds-card.js`.
3. In **Settings → Dashboards → Resources**, register
   `/local/backyard-birds-card.js?v=2` as a JavaScript module.
4. Import the view from `ha/dashboard.yaml`. Set `entity` to the common-name
   sensor and `scientific_entity` to its matching scientific-name sensor. The
   defaults point at BirdNET-Go Backyard. For an existing Overview dashboard,
   add the cards inside its Birds subview and retain its visibility conditions
   and back path.

The card uses Home Assistant's `logbook/get_events` WebSocket command. Its
rolling window contains the entries Home Assistant recorded for the common-name
sensor. Separate reports of the same species count separately when both appear
in Activity. Unknown and unavailable transitions are excluded. Home Assistant
may omit repeated reports that never produce a recorded transition, so counts
describe recorded detections. Scientific names are matched to the nearby
scientific-name entry for artwork lookup. With no matching name the card shows
its fallback artwork.

Historical rarity and BirdNET-Go detection links require information beyond
these Activity records. The default dashboard omits Rare Finds and uses
recorded activity for the counts and heatmap.

The standalone dashboard requires no Unraid REST route, token, or HA summary
sensor. The older optional summary export and FrameServer endpoint can still
serve existing consumers. Other BackyardBirds displays continue using their
existing snapshot pipeline.

## Optional color artwork

Export reviewed local illustrations to `/config/www/backyard-birds/` using
the offline exporter. It prefers bundled `*.original.png` masters:

```sh
python -m backyard_birds.ha_art_export --source-dir src/backyard_birds/assets/illustrations --house src/backyard_birds/assets/property-engraving.png --output-dir /YOUR/HA/config/www/backyard-birds
```

The dashboard uses `house.webp` and files such as
`birds/colaptes_auratus.webp`. Only export approved artwork.

## Verify and roll back

- Compare the Last Heard card and recent species against Activity for the same
  entities. Compare hourly totals over the same 24-hour window.
- Check that two separately recorded reports of the same species count twice,
  while unavailable transitions and duplicate copies of the same entry do not.
- Verify the empty state and that the card reports temporary query failures.
- Check desktop and Companion app layout and confirm the Birds back arrow and
  visibility conditions in the host Overview dashboard.
- To revert, restore the prior Birds subview card configuration and remove the
  JavaScript resource if no other cards use it.
