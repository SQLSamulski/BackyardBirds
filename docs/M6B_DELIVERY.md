# M6B — Seeed handoff preparation

The owner confirmed November 9 that neither Seeed device is ready. This PR implements the
host-side **file handoff** portion of M6B, not a deployed transport. M6B remains open until
firmware-specific delivery and physical checks pass. OG publishing stays independent.

## Local export

Start with a fresh native PNG from the normal renderer. Do not upscale an OG PNG.

```powershell
python -m backyard_birds export-seeed --profile seeed_e1003 --input output/seeed_e1003-activity.png --output-dir output/seeed-handoff
python -m backyard_birds export-seeed --profile seeed_e1003 --input output/seeed_e1003-activity.png --output-dir output/seeed-handoff --execute
python -m backyard_birds export-seeed --profile seeed_e1004 --input output/seeed_e1004-art_plate.preview.png --output-dir output/seeed-handoff --execute
```

The first command is a read-only validation/dry run. `--execute` writes local files only:

- `image.png`: byte-for-byte copy of the selected native source.
- `image.bmp`: native uncompressed 4-bit indexed BMP (`BI_RGB`), bottom-up padded scanlines.
- `manifest.json`: profile, size, orientation, source and output hashes, and explicit
  `delivery_ready: false`, `device_tested: false`, `approval: not assessed by export`.

E1003 uses 1872×1404 landscape, sixteen exact gray values. Its indexed BMP has black at index
0 and white at 15; these are BMP palette entries, not a verified driver-wire protocol. E1004
uses 1200×1600 portrait and the existing verified six-color pixel-code palette. The exporter
rejects invalid sizes, modes, gray levels and index/color mappings. Every BMP is independently
decoded and compared against every source RGB pixel before promotion. No scaling, dithering,
rotation, color adjustment, new generation or typesetting occurs during export.

Each export is an immutable `profile-sourcehash/` bundle. A sibling exclusive staging directory
contains incomplete writes; rename promotes the complete bundle. A matching valid export is
unchanged; corrupt bundles are retained and refused. Failures leave earlier bundles intact.
There is no mutable `current` pointer and no consumer watching the folder. Separate profiles
and source hashes cannot overwrite one another. Keep input files outside the output directory.
After process failure, inspect any remaining `.staging` directory and confirm export stopped
before removing it. Never delete an active export's staging directory.

This command accepts an explicit review PNG for offline file-format checking; exporting a
candidate **does not approve, activate or deliver it**. The bundle does not certify observation
freshness, species eligibility, provenance or a safe refresh cadence. Those checks belong to
the reviewed-art renderer and future delivery adapter. Do not point an unattended device at
these review folders. Do not mistake writing a BMP for a successful panel refresh.

## Firmware reference and open decisions

Checked November 9, 2026 against official Seeed sources:

- [Image cookbook](https://wiki.seeedstudio.com/reterminal_e10xx_with_arduino_peripherals/):
  model-specific SD image examples are available.
- [E1003 Gray16 example](https://github.com/Seeed-Studio/Seeed_GFX/blob/master/examples/ePaper/reTerminal_SDcard_Bitmap/reTerminal_E1003_SDcard_Gray16/reTerminal_E1003_SDcard_Gray16.ino):
  accepts indexed `BI_RGB` BMP and uses the 1872×1404 display configuration.
- [E1004 Color6 example](https://github.com/Seeed-Studio/Seeed_GFX/blob/master/examples/ePaper/reTerminal_SDcard_Bitmap/reTerminal_E1004_SDcard_Color6/reTerminal_E1004_SDcard_Color6.ino):
  accepts indexed BMP and targets 1200×1600. Its input image path and artistic conversion are
  firmware settings, not a verified network upload API.

For preprocessed sources, test original/native size, identity adjustments and no second
dither pass. **The stock examples decode to RGB and allocate further index/sprite buffers**;
file compatibility does not establish an ESP32 RAM guarantee. The existing
[Spectra memory warning](SPECTRA_COLOR.md) remains applicable. A production receiver should
use a tested low-memory/streaming path. Do not flash or change firmware based only on this PR.

## Remaining M6B acceptance

1. Record each actual board/panel, firmware name/version and available local transport.
2. Verify a native calibration image, landscape E1003 and portrait E1004 mapping without
   cropping, palette inversion or resampling. Measure RAM and physical refresh latency.
3. Implement/test the matching transport with explicit opt-in and per-device failure isolation.
   No guessed endpoint, public hosting, port forwarding or existing account changes.
4. E1003: compare three dashboard screens, scan all three contextual QR codes and inspect
   headings/chart/plant studies on the panel.
5. E1004: use reviewed masters; verify colors, inscription and rolling-24-hour unique-species
   rotation, Rare priority, configured 15/20-minute cadence and actual busy feedback. Do not
   overlap panel refreshes; skip identical content and retain a dated last-good plate on failure.
6. Record disconnect/reboot/recovery and cross-device isolation before calling M6B complete.

M6A physical OG acceptance also remains open. The M7 Docker/admin service and observation-
triggered seasonal color-generation job remain future work; export starts neither of them.
