# Browser bird notifications

An independent, optional service renders full-color observation pages for ordinary Android
browsers. It reuses Field Guide typography, sourced species notes, cached original artwork and
deterministic Pillow rendering. It neither replaces the e-ink renderer nor starts the collector,
art studio, admin worker or Terminus delivery. No generation credentials are needed.

## Responsibilities

Home Assistant owns notification eligibility and cooldowns, phone/watch delivery, per-display
enable switches, reveal gates, camera/voice priority, timeout and restoration. The existing
notification script dispatches asynchronously to the two display handlers. A display failure
cannot suppress a phone notification. The renderer only resolves an exact observation ID and
prepares its image/audio page; it does not subscribe to MQTT or generate another alert stream.

- `GET /display/observation/{id}?orientation=landscape` or `orientation=portrait`: browser route.
- `GET /api/observations/{id}/prepare?orientation=...`: native HA preparation with a JSON response.
- `GET /healthz`: readiness, source-code version and last render/error state.
- `POST /api/observations/{id}/listen`: sends only a prepared observation ID to a scoped native
  HA webhook. No HA access token or webhook secret is placed in the page.

Landscape is 1280x800 with art, facts and a large Listen control. Portrait is 800x1280 with
approximately 81% of its height reserved for uncropped artwork; a compact caption and the
exact-observation QR sit below. Portrait has no audio button. QR targets the observation's
`/ui/detections/{id}`, never a changing latest/daily page. The wrapper can optionally rotate a
portrait stage with `rotation=clockwise` or `counterclockwise` for physical mounting tests.

Local audio is the default (Office Portal). HA adds `speaker=music_room` for Music Room;
Listen then uses `music_assistant.play_announcement` on its Dot, at a controlled announcement
volume with no preliminary chime. MA handles pausing/restoring prior playback. The scoped
webhook accepts only the observation currently displayed there, requires an active bird page,
and rejects playback during a camera alert. A tap extends the native display timer to 30 seconds.

## Artwork and data

The service reads BirdNET-Go v2 detection/audio endpoints with bounded time/response size,
verifies the returned ID and rejects false positives. It accepts the validated current v2
event contract, without changing the existing version-guarded historical collector.

Approved plate masters are preferred. Owners can explicitly select cached unreviewed color
studies with `browser_catalog --include-cached-unreviewed-studies`; original identity/style/hash
checks are retained, rejected studies are excluded, and status is recorded as
`generated-unreviewed` in the service cache. This is not scientific approval or activation of an
E1004 rotation. Missing art produces honest text-only content, never a substitute species.
Species notes are existing sourced editorial text; no refresh-time AI prose or artwork calls.

Only a writable, separate state volume is used. The source catalog is mounted read-only.
Cache is bounded to 100 observations, audio to 8 MB per observation, and simultaneous HTTP
requests to four. Source-code changes invalidate the render cache; image URLs carry that version.
Recordings are fetched only for playback. Secrets and raw recordings must never enter Git.

## Separate container

1. Build from a specific feature/release commit; do not run the gift app's compose project.
2. Prepare a separate appdata directory with `catalog/`, `state/` and `secrets/`.
3. Export an explicitly selected library into that new catalog:

   ```sh
   python -m backyard_birds.browser_catalog --source EXISTING_COLOR_LIBRARY \
     --destination NEW_APPDATA/catalog --include-cached-unreviewed-studies
   ```

4. Copy `config/browser-display.env.example` to ignored `.env.browser-display` and set the
   BirdNET origin, LAN bind address, new appdata path and port.
5. Put the scoped native HA audio-webhook URL in `secrets/audio-webhook-url.txt`, readable only
   by the container's configured UID. No general HA token or OpenRouter key is needed.
6. Ensure state/secrets permissions match the configured UID/GID, then run:

   ```sh
   bash tools/deploy-browser-display.sh FULL_40_CHARACTER_COMMIT
   ```

The compose project is `backyard-bird-display`; it has `restart: unless-stopped`, a healthcheck,
a read-only root filesystem, no added capabilities, a 256 MB memory limit and 0.75 CPU limit.
Only the configured LAN IPv4/port is published. The gift compose file is not modified or run.

## Native HA installation and reveal

Install the optional deployment dependency locally: `pip install -e '.[deployment]'`.
Create a random scoped audio-webhook ID in a private file. With the renderer tested, use
`python -m backyard_birds.browser_install --help`; first run without `--apply`.

The installer backs up the exact affected HA files under `/config/backups/bird-display-*`.
It replaces only the Office page-opening action, appends an asynchronous Music Room dispatch
to the existing shared bird-notification script, and extends the existing music restore guard
to respect active bird alerts. Phone/watch actions and existing delays remain intact.
It preserves other script blocks byte-for-byte, keeps existing secrets, and removes the
backed-up prototype package to avoid duplicate definitions. Installation does not enable alerts.

Validate HA configuration, reload helpers/REST commands/scripts/automations, then enable Office.
Music Room's notification switch stays OFF before Christmas. A native dated release automation
enables it at the reveal helper's time, or on the next HA start if that time was missed.
A persistent completion flag prevents later restarts overriding a manual disable after reveal.
Its native policy additionally requires both the current time AND the original observation
time at/after the reveal helper. This exactly matches
the existing Christmas recipient rule, preventing old held notifications appearing at reveal.
Both epoch-valued and timezone-aware string observation timestamps are supported.

The example reveal is December 25, 2026, 07:00 in HA's local timezone. Set the helper explicitly
for another date before enabling Music Room. Its enable switch remains a separate kill switch.
Native input booleans restore their state across restarts; the transient alert-active
flag resets off. New alerts are never replayed merely because HA or the service restarted.

Manual testing uses `script.field_guide_browser_preview` with observation ID, display and
orientation. This explicitly bypasses reveal, does not notify phones, and does not simulate
production sensor/MQTT events. Music Room clears after 30 seconds and restores the current
music/slideshow; cameras cancel the bird timer and take priority. Office retains its existing
occupancy/voice/camera guards, timeout and chime, with its legacy page as renderer-failure fallback.

If rollback is needed, use `tools/rollback-ha-browser-display.ps1` with the exact generated
backup directory: dry-run first, then `-Apply`, followed by HA validation/reloads. This copies
only known backed-up files and removes only the new package if it did not previously exist.
Use the backup before unrelated subsequent secret edits, since the secrets file is restored too.

## Music/camera source preservation

The existing lightweight music page is retained as
`assets/browser/music-room-display.template.html`. Replace its explicit webhook placeholder
locally during installation; never commit a real webhook ID. The corresponding music/camera
HA reference exports under `config/ha_music_room_*.example.yaml` use example origins, a generic
phone entity and secret device bindings. They document the existing setup; the bird installer
does not replace those packages wholesale or change camera chime policy.

## Verification

Run `ruff check .` and `pytest -q` with development/deployment extras installed. Browser tests
cover deterministic profiles, unknown/invalid data, long names/DST, decoded exact-observation
QRs, file/route boundaries, lazy matching audio, cache bounds, safe fixed origins, source
failure, scoped speaker forwarding and idempotent HA edits preserving unrelated scripts.

For full visual review, capture one fresh read-only source snapshot and render all seven
legacy outputs plus Activity continuation pages, checking native dimensions/modes/palettes and
all dashboard QRs. Keep live observation inputs, recordings and review screenshots in ignored
output. Publish only explicitly sanitized/synthetic review artifacts to a public Git repository.
