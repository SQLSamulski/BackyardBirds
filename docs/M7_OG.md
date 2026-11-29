# M7 OG deployment on Unraid

For the optional sunrise-based Companion device-wake schedule and its historical
analysis, see [Companion scheduled refresh](COMPANION_REFRESH.md).

One container runs the existing BirdNET-Go collector and Terminus worker alongside
an authenticated admin UI. The OG keeps its existing Terminus registration and
playlist. E1003, E1004 and Portal appear as deferred entries.

The admin UI shows source age, worker health, last accepted Terminus handoff and
native previews for the OG dashboard and all Activity continuations. Save polling,
rotation, latest-bird hold and publish intervals, or pause delivery, from the UI.
Settings apply at the next worker poll and persist in `data/state/admin-settings.json`.
Pause holds the last delivered frame. A Terminus acceptance is a server-side check;
verify the actual e-ink refresh at the device.

## Prepare the appdata directory

1. On Unraid, copy this checkout to a build location and create
   `/mnt/user/appdata/backyard-birds/{config,secrets,data}` (or set `BACKYARD_APPDATA`
   to your chosen directory). Make data writable and config/secrets readable by
   the container UID/GID (default 99/100); restrict secret files to that identity.
2. Copy `config/m7-terminus.example.json` to appdata `config/terminus.json`.
   Set the correct BirdNET-Go and Terminus LAN origins, OG device ID, and
   `image_origin` to the Unraid LAN IPv4 address on port 8765.
   Set optional `birdnet_public_url` to the phone-facing origin for QR codes
   (for example, `http://birdnet-go.local:8180`). The worker fetches from
   `birdnet_url`. Verify the QR origin from a phone on the same network.
3. Place the existing Terminus credential JSON in
   `secrets/terminus-credentials.json`. Create a separate strong password of at least
   16 characters in `secrets/admin-password`. The admin username is `admin`.
4. Set `BACKYARD_LAN_IP` to the Unraid LAN IPv4 address in your local Compose
   environment. The frame port binds to that address so Terminus can fetch verified
   PNGs. Keep it within the LAN. Admin defaults to the Unraid loopback address.

The example starts with delivery disabled. Run:

```sh
docker compose config --quiet
docker compose up -d --build
docker compose logs --tail=50 backyard-birds
```

From your workstation, open an SSH tunnel and then visit `http://127.0.0.1:8080/`.
Replace the placeholder with your Unraid host, and adjust the port if overridden.

```sh
ssh -N -L 8080:127.0.0.1:8080 UNRAID_HOST
```

For direct LAN browser access, put an HTTPS reverse proxy in front of the admin
endpoint with access restricted to your network. Basic authentication is carried
inside the SSH tunnel or HTTPS connection. The Docker health check covers admin
listener availability; use the page for worker, source and handoff status.

## Cut over from the Windows trial

1. Stop the Windows worker and verify the process has exited. Keep a backup of its
   state and data directories. Keep only one publisher active for the OG.
2. Copy the Windows worker's `terminus.json` into appdata `data/state/terminus.json`.
   This carries the owned playlist and screen IDs and the original playlist for
   rollback. Copy its `frames/` into `data/state/frames/` to preserve previously
   referenced images, and copy its BirdNET cache, selection database and illustration
   catalog into appdata `data/`. Leave out the Windows lock marker. Copy only after
   the writer is stopped so the SQLite files are consistent.
3. Change `enabled` to `true` in the appdata config and restart the container with
   `docker compose restart backyard-birds`. Confirm the first accepted handoff,
   check the OG's next wake, and verify quiet rotation and recovery after restarting
   the container. Linux releases its state directory lock when the worker exits,
   including after a forced stop.
4. Verify pause/resume in the UI. If you need to move back to Windows, stop Docker
   first and transfer the current ownership state and cache back before restarting
   Windows. To detach the app entirely, stop it and use the documented
   [Terminus restore command](M6A5_TERMINUS.md) against the same state and config.

```sh
docker compose stop backyard-birds
docker compose run --rm --no-deps --entrypoint python backyard-birds \
  -m backyard_birds terminus-restore --config /config/terminus.json --state-dir /data/state
# After confirming the target and original playlist, repeat with --execute.
```

The example reuses cached and bundled artwork. To enable paid generation, migrate the
existing authorized job, key and shared ledger together and configure their container
paths. Keep the key in `/secrets` and the existing ledger on the writable data volume.
Carry the same authorization and remaining budget through the move.

Back up `config/`, `secrets/` and `data/` while the service is stopped. Protect the
backup as credentials.

## Unraid smoke test

On November 11, 2026, the image built from commit `1914d2c` on Unraid 7.3.3
with Docker Compose v5.5.0. The isolated test project reached healthy status
and used its own appdata directory. The admin endpoint was bound to host
loopback and rejected anonymous requests. Authenticated requests loaded the
admin page, rejected a missing form token, and saved settings.

A read-only BirdNET-Go sync from inside the container rendered five OG views.
After a container restart, all five previews still loaded as native 800×480
1-bit PNGs and the saved poll interval remained in effect. A separate test
confirmed that the Linux state lock recovers after an abrupt process exit and
rejects a concurrent writer.

The smoke instance remains running with delivery disabled. It used no Terminus
credentials or production playlist state. The existing Windows worker remains
responsible for OG delivery until the cutover above.
