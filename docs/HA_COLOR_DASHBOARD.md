# Home Assistant color field guide (PR review candidate)

## Outcome

This is a responsive LCD/mobile/tablet/desktop counterpart to our e-ink field guide.
It emphasizes Last Heard and the rolling 24-hour activity chart, with separate cards
for Recently Heard, Rare Finds and summary statistics.

The visual direction is cream field-guide paper, fern/spruce green, muted copper,
classic serif headings, the custom house illustration and scientific bird art.
This is not Pokemon styling, nor a screenshot scaled from e-ink.

## Architectural decisions

- Existing BirdNET-Go read-only snapshot and historical selection remain authoritative.
- Sync emits a bounded semantic ha-summary.json from the SAME snapshot as the e-ink screens.
- Existing frame server optionally serves /ha/summary.json with a separate
  X-Backyard-Token header. Omission leaves the endpoint disabled (404).
- Home Assistant REST sensor makes the authenticated read. The browser only sees
  the ordinary HA entity and local /local/ artwork, not credentials or raw recordings.
- The card is dependency-free JS, native Lovelace, and responsive with CSS grid.
- A click on Learn & Listen opens the relevant BirdNET-Go detection. This is
  LAN-only by default, even when HA itself is remote via Nabu Casa.
- E-ink/Terminus/HA MQTT behavior is unchanged unless the owner opts in.

## 1. Enable read-only feed on Unraid

After PR review, create a strong random token outside Git. Put it in an appdata
file such as /mnt/user/appdata/backyard-birds/secrets/ha-read-token.
Use appropriate file ownership/permissions for the existing container user.

Add this optional field to the EXISTING local terminus.json configuration
(saved under appdata/config):

    "ha_token_file": "../secrets/ha-read-token"

Paths are resolved relative to the config folder; adjust to your layout.
The token is never committed or put into browser JS. Restart the companion after
backing up its current config/container release.

On the LAN verify a GET to:
    http://UNRAID_LAN_IP:8765/ha/summary.json

with the private HTTP header X-Backyard-Token. Expected 200 JSON; 403 without
correct token; 404 if disabled; 503 if the summary is not ready.

## 2. Add the REST sensor to Home Assistant

Add one secret to HA secrets.yaml:

    backyard_birds_token: "YOUR_DIFFERENT_RANDOM_TOKEN"

Copy ha/rest-sensor.yaml as an additional item under top-level rest: in
configuration.yaml; replace UNRAID_LAN_IP with your actual Unraid IP.
Do not duplicate the rest: key if it already exists.

Check HA configuration, restart HA, and verify sensor.backyard_birds exists
with featured, recent, activity and source timestamps in its attributes.
Its state is the count of 24-hour sound events, not individual birds.

HA Recorder may accumulate large changing attributes at 120-second intervals.
Consider excluding sensor.backyard_birds from Recorder after confirming the
display; excluding history storage does NOT stop normal live dashboard updates.

## 3. Install the custom card

Copy ha/www/backyard-birds-card.js to:
    /config/www/backyard-birds-card.js

Settings -> Dashboards -> Resources -> add JavaScript module:
    /local/backyard-birds-card.js?v=1

Import ha/dashboard.yaml as a YAML dashboard (or create the cards in the Raw
configuration editor), and verify the entity_id used by the card.

Supported modes:
- overview: latest species, featured art, fact, activity and recent detections
- activity: 24-hour event bars and top 12 species hourly color heatmap
- recent: latest eight DISTINCT species, each linking to BirdNET-Go
- rare: locally uncommon findings, only if adequately assessed
- stats: 24-hour KPIs and chart

Sections view plus custom-card media queries supports mobile, tablet and desktop.
On narrow displays the heatmap becomes horizontally scrollable with labeled rows.

## 4. Optional color artwork

From a local repository checkout, run the offline art conversion:

    python -m backyard_birds.ha_art_export --source-dir src/backyard_birds/assets/illustrations --house src/backyard_birds/assets/property-engraving.png --output-dir /YOUR/HA/config/www/backyard-birds

Alternatively, run it into a temporary folder and copy the resulting files to
HA /config/www/backyard-birds/. It prefers bundled *.original.png master
images and falls back to existing native artwork if no original exists.
This is NOT an approval process: only supply properly licensed/reviewed source
images, particularly when exporting additional E1004 color candidates.
The initial shipped artworks include limited species coverage, not full color
images for every bird. Where absent, the card shows a deliberate decorative
placeholder. Adding properly reviewed color artwork by scientific name later
requires NO code changes.

Example file:
    /config/www/backyard-birds/birds/colaptes_auratus.webp

The house header:
    /config/www/backyard-birds/house.webp

The dashboard never embeds OpenRouter API keys or makes paid model requests.

## Testing

1. Latest event changes: card responds when the HA REST sensor refreshes.
2. Repeated calls from one species: recent list remains DISTINCT; counts retain
   all sound events.
3. Rolling 24-hour chart across midnight or DST: same UTC bins as e-ink.
4. No activity: useful empty states, not fake birds.
5. BirdNET-Go down: stale source status appears, prior data preserved.
6. Unavailable art: fallback remains legible. Test one reviewed color bird image.
7. Token absent/wrong: 403 or 404; not anonymously readable.
8. Physical mobile/tablet/desktop and HA Android app tests before Christmas.

## Failure and rollback

The new endpoint is disabled until ha_token_file is configured. If HA sensor
fails, no e-ink functionality should be affected. Rollback by removing the
optional token field and HA REST sensor, resource, and dashboard. Restore the
previous pinned Unraid image if necessary.

This PR is development code only. No live HA, Unraid, BirdNET, Terminus or
TRMNL configuration has been changed, and no physical acceptance is claimed.
