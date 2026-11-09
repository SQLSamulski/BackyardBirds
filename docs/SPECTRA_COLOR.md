# E1004 hand-colored art and Spectra 6 review

The owner's November 9 refinement supersedes the early monochrome composition study:
the E1004 is a collectible, originally composed **hand-colored copperplate/watercolor plate**.
Bird and seasonal native vegetation form one composition. Pure white paper is intentional;
no ivory cast, fake aging or grain. The only visible lettering is a restrained common name,
italic scientific name and observation-date inscription. No divider, paragraph, Rare badge,
clock, preview label or dashboard controls are printed in the art. Rare priority remains in
the rotation selector. Review status, provenance and richer accounts live outside the plate.

## New sample and review

The White-throated Sparrow sample uses an original **1024×1536 RGB Sunburst master**,
composed from text with autumn dogwood foliage/fruit for coastal Virginia in November.
No Audubon plate, source photo or household recording was uploaded. The complete original,
generation/cost metadata and native comparison files are review artifacts, not approved assets.
Nothing replaces the accepted OG Sparrow engraving or installs this candidate into rotation.

Art-direction references are the compositions of Audubon's plates
[VIII](https://www.audubon.org/art/birds-of-america/white-throated-sparrow),
[CXIV](https://www.audubon.org/art/birds-america/white-crowned-sparrow),
[LXIV](https://www.audubon.org/art/birds-of-america/swamp-sparrow) and
[CIV](https://www.audubon.org/art/birds-america/chipping-sparrow).
Extract botanical structure, hand coloring, asymmetry and negative space; do not copy a plate.
Modern field-mark review uses [Cornell's identification account](https://www.allaboutbirds.org/guide/White-throated_Sparrow/id).
Dogwood morphology/seasonality is grounded in the
[University of Rhode Island fact sheet](https://web.uri.edu/wp-content/uploads/sites/2078/Cornus-florida.pdf)
and [Smithsonian Gardens](https://gardens.si.edu/collections/explore/object/ofeo-sg_2011-1478A).
The scene is representative illustration, not evidence that the recorded individual was
feeding on that plant or had a particular sex, age or pose.

The measurable quality guard rejects effectively monochrome accepted masters (less than 12%
of nonwhite sampled pixels with substantial chroma). This cannot establish botanical or
ornithological accuracy. `plate-import` additionally requires explicit `color_review` and
`botanical_review`, along with field marks, rights, native preview, reviewer and notes.

## Source-verified export target

Read the official [E1004 hardware documentation](https://wiki.seeedstudio.com/getting_started_with_reterminal_e1004/),
[image cookbook](https://wiki.seeedstudio.com/reterminal_e10xx_with_arduino_peripherals/),
[E1004 SD color example](https://github.com/Seeed-Studio/Seeed_GFX/blob/master/examples/ePaper/reTerminal_SDcard_Bitmap/reTerminal_E1004_SDcard_Color6/reTerminal_E1004_SDcard_Color6.ino)
and [dither implementation](https://github.com/Seeed-Studio/Seeed_GFX/blob/master/examples/ePaper/reTerminal_SDcard_Bitmap/reTerminal_E1002_SDcard_Color6/dither.cpp).
The actual nearest-color function uses unweighted squared RGB distance despite an earlier
comment saying weighted. The E6 implementation does not apply its gamma argument; compatible
fallback therefore uses identity adjustments. These details are tested rather than inferred
from the marketing color names.

| Pixel code / palette index | Color | Reference preview RGB |
| --- | --- | --- |
| `0x0` | White | 255, 255, 255 |
| `0x2` | Green | 29, 185, 84 |
| `0x6` | Red | 229, 57, 53 |
| `0xB` | Yellow | 255, 216, 0 |
| `0xD` | Blue | 0, 76, 255 |
| `0xF` | Black | 0, 0, 0 |

PNG previews contain these actual indexed pixels. The reference RGB swatches are **not
measured reflectance or a physically calibrated panel simulation**. Brown/olive mixtures and
gray shading use diffusion, so judge both native dots and appearance at physical viewing distance.

Export is uncompressed **4bpp indexed BMP (`BI_RGB`)**, with a 16-entry RGBQUAD table,
bottom-up rows, four-byte scanline padding and the left pixel in the high nibble. The 1200×1600
raw code payload is exactly **960,000 bytes**; BMP is **960,118 bytes**. A round-trip decoder
checks every exported color. Files also include a `.e6` raw-code payload for driver integration;
it is not presented as a network protocol or directly uploadable TRMNL asset.

Seeed's [current TRMNL firmware notes](https://wiki.seeedstudio.com/reterminal_e10xx_trmnl/)
explicitly say E1004 content is monochrome under TRMNL. The full-color **SD-card BMP example**
is the verified code-level compatibility target. For preprocessed images use matching palette
mapping and `DITHER_NONE`, identity brightness/gamma and native dimensions on the receiving
firmware; do not repeat artistic conversion on the ESP32. We have not flashed, sent files to,
or measured an E1004 here. Wireless full-color delivery and physical refresh/calibration remain
M6B gates. Browser beauty alone is not hardware acceptance.

The format compatibility check is not a complete RAM guarantee for the example sketch.
Its RGB decode + one-byte indices + sprite total **8,640,000 bytes**, already above 8 MiB
before error buffers/overhead. The report records this mismatch. A production receiver must
stream the prepacked data or use a separately verified low-memory BMP path; it must not
rebuild all these buffers or diffuse full-resolution RGB on the ESP32. No successful physical
transmission or receiver memory test is claimed here.

## Reproduce all five conversions

```powershell
python -m backyard_birds spectra-study --master path/to/original.png --scientific-name "Zonotrichia albicollis" --common-name "White-throated Sparrow" --observed 2026-11-07 --output-dir output/spectra
```

This preserves the original bytes, creates the native RGB plate, and compares no dithering,
Bayer 8×8, Floyd–Steinberg, Jarvis–Judice–Ninke and Atkinson. Floyd–Steinberg is the selected
default; Jarvis is the primary alternative. Every method has a native PNG, BMP, raw code file
and palette-coverage report. `selected.png`/`selected.bmp` match `--method`.

Controls: `--gamma`, `--brightness`, `--contrast`, `--saturation`, `--strength`, `--white-point`
and `--neutral-chroma`. All are bounded. Use `--seeed-compatible` for the explicit reference
integer/clamped diffusion and Bayer behavior, with identity adjustment/strength values.
The enhanced default FS path uses Pillow diffusion, so it is not claimed to be byte-identical
to Seeed's integer implementation. Neutral-chroma protection keeps gray feathers from turning
orange/blue; white-point masking preserves paper independently of brightness; a separate
lettering mask prevents dither in the inscription. Bright yellow lores retain their own color.
The source master is never altered. Processing runs on the host, with no ESP32 dependency.

`review.html` is an offline **Spectra 6 Preview** comparison with method selection, numeric
controls and coverage. Changing adjustment controls prepares the CLI regeneration command;
images do not pretend to update through a CSS filter. Run the command and reload. The Docker
admin UI does not exist yet; M7 must integrate this conversion/configuration interface into
that planned UI rather than claiming a new running web service in M5.5.

The calibration plate includes native swatches/codes, brown/olive/orange ramps, sixteen grays,
fine hatching, small serif lettering and white/ivory samples. Its RGB and quantized PNGs are
included for later on-device comparison. Hardware measurements may revise the profile.

## Other displays and retained defaults

All three existing OG dashboards remain **800×480 mode 1**; 800×400 in the supplied brief
does not override the established hardware contract. E1003's default remains the three native
**1872×1404 landscape dashboards**. The color study additionally exports an optional native
**1404×1872 grayscale portrait art study** and an **800×480 landscape monochrome art study**.
These are separate review adaptations, not new default dashboard modes. OG lettering is
recomposed separately; `--og-crop x y right bottom` is an explicit reviewed art-detail crop,
not a shrunken entire portrait page. Preserve the full animal in any such crop.

Each device keeps its own rendering/color settings. For E1004 rotation pass a settings JSON
via `render --color-settings path.json`. Rendering-signature changes can refresh at the next
scheduled slot without causing immediate clip-driven updates. No model calls occur in rotation.
