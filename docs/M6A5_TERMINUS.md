# M6A.5 — BirdNET refresh through the working Terminus OG

The owner reports the OG working with **http://192.168.1.249:2300** and resumed integration
on November 10. This foreground adapter keeps that existing Terminus server and firmware.
It is not a replacement BYOS server, cloud integration, MQTT consumer or admin interface.

## Intended behavior

- Poll BirdNET read-only every **60 seconds** by default. Prepare a missing engraving through
  the existing enabled job and original shared ledger, then render a completed OG set.
- A newer latest event prioritizes **Latest Bird Heard**. A repeated clip of the same species
  updates the span/count and restarts the hold. Bursts coalesce to the latest event seen at
  polling time; not every intermediate bird is promised a physical refresh.
- Quiet time rotates **Backyard, Activity, every Activity continuation, Field Guide**, then repeats.
  Use only the current manifest's dynamic playlist, never old files found by globbing.
- New observations interrupt any view at the next collector poll/allowed handoff. After
  the Backyard hold, resume with Activity. The app cannot remotely wake a sleeping kit;
  physical display follows its next firmware poll. Do not describe this as instant push.
- Requested hold and idle rotation each default to **five minutes**. Effective intervals
  cover at least the device's reported refresh interval plus one poll. This provides a wake
  opportunity, not a physical display acknowledgement. A continuous stream can hold Backyard.
- Publish at least **60 seconds** apart; skip identical accepted bytes. UTC instants handle
  DST, and a rewind in event timestamp/ID does not reannounce an observation.
- Stale, incomplete, artwork-failed, tampered or concurrently replaced render sets cannot
  publish. Retain Terminus's current frame on failure; an attempted failed mutation waits
  at least five minutes before another attempt. Authentication rejection stops the worker.

Updating Terminus does not wake a sleeping OG. Its refresh, sleep, firmware and device-key
settings remain intact. Record actual wake behavior before tuning intervals. Collection uses
the existing bounded history-plus-24h sync each poll; increase the poll interval for large
histories rather than changing the working MQTT/HA configuration.

## Local configuration

Copy `config/terminus.example.json` to ignored `data/terminus.json`. Relative file paths
resolve against the config file. The sample is disabled until `enabled` is deliberately true.
Create ignored `data/terminus-credentials.json` with either:

```json
{"login": "YOUR_TERMINUS_LOGIN", "password": "YOUR_TERMINUS_PASSWORD"}
```

or `{"access_token": "YOUR_SERVER_JWT"}` for a short-lived trial. This is a **server API**
credential, not the OG's device API key. Login/password supports renewing an expired session
once after a 401. Tokens/passwords never enter delivery state, reports or AI requests.

Set `device_id` if multiple 800×480 devices exist. Null requires exactly one matching OG;
the adapter reads its model ID instead of guessing. `terminus-check` exposes only safe
device metadata, never its MAC or API key, and never calls firmware `/api/display` or `/api/setup`.

`image_origin` is the address **Terminus can reach for this app**, not automatically the
Terminus host. For an app on the same Unraid host with mapped port 8765, the sample
`http://192.168.1.249:8765` applies. A Windows trial needs the Windows host's LAN address.
The configured listener/port must be reachable from Terminus. No public hosting, port
forwarding or directory-wide file server is needed.

Illustration settings must reference the existing enabled Sunburst job, protected key and
**original shared spend.sqlite3**. Preserve catalogs, journal and ledger when moving storage;
do not create a fresh allowance. Use persistent appdata outside OneDrive for active state.

## Inspect, dry run, execute

```powershell
python -m backyard_birds terminus-check --config data/terminus.json
python -m backyard_birds terminus-run --config data/terminus.json --data-dir data/birdnet --render-dir output/live --state-dir data/terminus-og
python -m backyard_birds terminus-run --config data/terminus.json --data-dir data/birdnet --render-dir output/live --state-dir data/terminus-og --once --execute
```

Without `--execute`, the runner reads an already completed fresh render and prints a plan;
it does not poll, read credentials, listen or write state. Sync explicitly before dry-run
review. Disabled mode simply reports disabled. Execution authenticates first and starts
the collector and read-only frame listener. `--once` stops after one cycle; omit it for the
foreground worker. Ctrl+C stops it. No startup task, service or container is installed here.

## Verified handoff, persistence and restore

First execution persists an ownership name and prior device playlist, then creates two
app-owned screen slots and a manual two-item playlist. It verifies native image pixels
before attaching only the selected OG. User-owned resources remain intact. Later writes
update the inactive slot, download/verify its 800×480 mode-1 PNG, then switch the playlist's
current item. Stable item IDs avoid rebuilding a playlist while the device polls. At most
two managed screens are used. Resource-name recovery handles ambiguous creates without
blindly repeating POST. External device/playlist changes are not silently overwritten.

Only `/frames/<SHA256>.png` is served from the dedicated spool, with a content-hash check.
There is no directory listing, credential/JSON access or write route. The listener runs
only during execution. Terminus caches the image, so it survives a successful one-shot
exiting. The spool retains a bounded recent set; it is separate from the artwork catalog.

Persist `terminus.json`, `health.json` and `frames/` under `--state-dir`. State includes
resource IDs, original binding, schedule/event identity and hashes; no credentials. A lock
prevents concurrent workers sharing it, and an already managed OG rejects a new state-directory
takeover. Inspect running processes before manually removing a stale lock. Failures do not
advance accepted observation/rotation state. Server acceptance is not physical acceptance.

Stop the worker, then review and restore its previous playlist:

```powershell
python -m backyard_birds terminus-restore --config data/terminus.json --state-dir data/terminus-og
python -m backyard_birds terminus-restore --config data/terminus.json --state-dir data/terminus-og --execute
```

Restore checks ownership and deletes no resources. It suspends delivery; explicitly resume
using `terminus-run ... --execute --reconnect`, with the original state directory.

## API basis and remaining acceptance

Sources checked: official [API documentation](https://github.com/usetrmnl/terminus/blob/main/doc/api.adoc),
[screen creation](https://github.com/usetrmnl/terminus/blob/main/app/actions/api/screens/create.rb),
[preprocessed image handler](https://github.com/usetrmnl/terminus/blob/main/app/aspects/screens/upserters/preprocessed.rb),
[manual playlist update](https://github.com/usetrmnl/terminus/blob/main/app/actions/api/playlists/patch.rb)
and [item serialization](https://github.com/usetrmnl/terminus/blob/main/app/serializers/playlist.rb).
Server contracts evolve; verify the installed instance before using mutations.

November 10 live trial: authenticated device discovery, private-LAN callback and a verified
native-image handoff succeeded. The owner confirmed that the physical OG showed the fresh
Latest Bird Heard page with the correct bird, timestamp and layout. Its firmware reports
1.8.18 and its configured wake interval remains 900 seconds. The worker is running on the
Windows development computer; that computer must remain awake. Terminus remains on Unraid.
This does not claim physical acceptance of every continued Activity page or long-run recovery.
Offline tests cover scheduling, source/server loss, ownership and restore; remaining hardware
checks include every idle page, restart/recovery and prolonged operation. Persistent Unraid
service packaging/admin remains M7; this PR supplies the foreground integration worker.
