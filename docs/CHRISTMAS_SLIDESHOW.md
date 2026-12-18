# Temporary Christmas slideshow

Music Room can use Fully Video Kiosk's native image playlist while the private
Immich server is being prepared. No new website, image server, subscription,
JavaScript animation, or renderer process is required.

## Installation and recovery

1. Prepare the selected images as 1280 × 800 JPEGs, using original landscape compositions that fill the complete screen.
   The selected three modern illustrations total about 1.7 MB.
   Source and artist information is in `config/christmas-artwork.sources.json`;
   the selected original JPEGs and generation prompts are in `assets/christmas/`.
   Private screenshots and the discarded historical reproductions are excluded.
2. Copy only those JPEGs over USB ADB into `/sdcard/ChristmasModern/`.
   `config/fully-christmas-playlist.example.json` documents the native playlist.
3. Back up the actual HA music package, package-local secrets, and Fully settings.
   Preserve Fully's original `startURL` privately under the package-local secret
   `music_room_display_standard_slideshow_url`.
4. Apply the Christmas helper, idle branch and helper-state trigger from the music
   package reference export to the existing package. Do not replace a production
   package wholesale: local device IDs, URLs, controls and bird guards must survive.
5. Validate HA configuration and reload input booleans, scripts and automations.
   Enable `input_boolean.music_room_display_christmas_slideshow`.

The switch restores its state across HA restarts. When enabled and idle, HA stops
any temporary playlist, uses `about:blank` as the idle wallpaper/start URL, then
starts Fully's local image playlist with looping and 60 seconds per image.
The Video Kiosk Show URL/Filename setting (`showNameForMedia`) is disabled;
this is separate from the browser's `showItemUrl` option.
This removes the external demo's WebView work from the idle display. Camera and
music actions retain their priority; their existing restore action chooses the
appropriate current content. The shared restore guard continues to respect bird
alerts. The switch itself does not enable bird notifications or change reveal time.

Turn the Christmas switch off to restore the saved original startup URL and
normal slideshow behavior. Existing wake/reconnect triggers restore current
content through HA. Without HA connectivity, Fully retains its last saved native
playlist; camera/music control and alert delivery still require the LAN and HA.
Frameo remains Home; no vendor update service or permission change is needed.

Fully PLUS single-device activation is attached to the device ID: there is no
single-license key to copy into this repository. An app-only restart recognized
the purchased license during testing. License IDs and purchase details remain private.

## Regression check correction

The OG Activity pixel test previously expected `e4a605d2…`. The exact synthetic
fixture rendered by unchanged main (`dd147ae`), November renderer (`5db2c16`),
and this branch instead produces `d9281c41…`. The Activity renderer, its fonts,
components and fixture were unchanged in the browser-display feature. Visual
review confirmed the stable output, so only that stale expected fingerprint was
recaptured. No renderer behavior, golden assertion strength or deployed gift
application was changed to make the check pass.
