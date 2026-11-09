# M6A — OG delivery and learn/listen QR

Software is ready for dry-run review. The owner is assembling a separate OG; the existing
paired device remains untouched. Physical refresh, playlist timing and phone playback remain
open acceptance checks. M6B Seeed transport and M7 Docker/admin UI remain separate.

## Recommended device setup

1. Flash the official [TRMNL firmware](https://trmnl.com/flash) and pair as a separate device
   in the existing account. For DIY hardware, follow [BYOD](https://docs.trmnl.com/go/diy/byod):
   select the exact supported board/panel model, register its MAC and supply its required
   per-device license. Use landscape 800×480, two colors. Keep the existing OG's key/settings.
2. Add three [Webhook Image](https://help.trmnl.com/en/articles/13213669-webhook-image)
   plugin instances: Backyard, Activity, Field Guide. Set full-screen playlist entries, not
   mashups. Keep device validation enabled and select the new OG model. No Liquid template,
   Account API key, public image hosting or port forwarding is needed.
3. Copy `config/trmnl.example.json` to ignored `data/trmnl.json`. Configure only locally:

   ```json
   {
     "enabled": true,
     "webhooks": {
       "backyard": "<private HTTPS URL from Backyard's Webhook Image settings>",
       "activity": "<private HTTPS URL from Activity's Webhook Image settings>",
       "field_guide": "<private HTTPS URL from Field Guide's Webhook Image settings>"
     }
   }
   ```

   Each configured screen needs a different plugin URL. Any subset is supported. Treat URLs
   as passwords; give Codex only the file path. Disabled is the default.
4. Start with five-minute **device refresh**, if available, and a repeating three-screen
   playlist. Verify actual timing on the assembled device; cloud acceptance does not force
   physical refresh or the next playlist entry.

## One-shot publishing

Run the normal `sync` command first, including the authorized missing-art workflow in
`AGENTS.md`. Sync now records all three PNG hashes in its completed `status.json` manifest.
Old manifests must be regenerated, not hand-edited.

```powershell
python -m backyard_birds publish-og --config data/trmnl.json --render-dir output/live --state-dir data/og-delivery
```

This **dry run** validates configuration, images and source freshness without networking or
state writes. Repeat with `--execute` for actual uploads. Sync/render/import alone never
publish. No account/playlist changes, timer, scheduler or service are installed.

The transport is one POST of PNG bytes (`Content-Type: image/png`) per image webhook, not
Private Plugin JSON merge variables. Official limits checked November 9, 2026: 1 MB/image,
12 uploads/hour. For future scheduling of a **three-screen batch**, start no faster than every
15 minutes (12 total uploads/hour), independent of device polling. Per-endpoint protection
also requires five minutes between attempts, including failures. HTTP 429/503 `Retry-After`
is persisted. There are no automatic retries, including after ambiguous timeouts.

All configured inputs are validated before any upload: PNG 800×480 mode `1`, under 1 MB,
matching the completed sync manifest, source within one hour and no more than five minutes
in the future. Stale/error/mixed or modified files refuse delivery. Finish sync before publish.
Identical successfully uploaded bytes are skipped. Failures retain each screen's last-good
image/state and do not block other screens. Remote redirects are never followed.

State stores endpoint hashes, sanitized results, attempt/success times, image hashes and
last-successful PNGs; never webhook URLs, response bodies or raw audio. Persist this directory.
A lock rejects concurrent publishers sharing it. After a process/power failure, verify that
publishing has stopped before manually removing `publish.lock`; don't bypass the lock/cooldown
with a new state directory. Cloud acceptance after a timeout cannot be rolled back.

Invalid inputs/upload failures exit nonzero. `uploaded` means HTTP 200 acceptance, not a
physical refresh. `cooldown` means deferred; `unchanged` means identical bytes were accepted
previously. The device retains its last image when no replacement is uploaded.

## QR destinations and audio rights

OG **and E1003** Backyard keeps the **Learn & Listen** label and opens the latest BirdNET-Go
detection for the bird displayed, per the owner's November 9 revision. When the latest bird
has a grouped span, use that span's latest event ID, not its first event or a species-reference
page. Playback is the backyard recording supplied by BirdNET-Go where available; we do not
download, redistribute or upload home audio to AI/cloud providers. Verify unavailable-clip
behavior in BirdNET-Go on a phone; this renderer does not promise that every event has audio.

Activity retains BirdNET `/ui/dashboard`; Field Guide retains the selected study detection.
Empty data falls back to the dashboard. All three destinations require home LAN/Wi-Fi, and
explicit fixture URLs remain unchanged. Offline tests decode the latest event and empty-state
targets on both dashboard profiles. Physical scanning and phone playback remain unverified.

All QR codes use correction M, at least three pixels/module and a full four-module quiet zone.

## Physical acceptance still required

- Verify all three full-screen entries and actual playlist/refresh cadence on the new OG.
- Compare uploaded pixels to local PNGs and measure physical refresh; verify unchanged skips.
- Scan all three with a phone: correct Backyard species/playable attributed audio, Activity
  chart and Field Guide study detection. Check unavailable internet/audio and LAN access.
- Disconnect source/publisher; confirm last-good retention and recovery on reconnection.
- Review e-ink readability, scanning and power behavior. Record findings before declaring
  M6A complete. No current test claims hardware or phone acceptance.
