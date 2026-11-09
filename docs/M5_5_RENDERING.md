# M5.5 native renderers and offline art rotation

The default CLI and `sync` still produce the three OG 800×480 mode-1 dashboards. E1003
adds independently laid-out 1872×1404 grayscale dashboards, drawn at native resolution from
semantic data and verified full artwork originals. It never scales an OG screenshot or a
386×340 illustration derivative. Its body font is the bundled scalable Liberation Sans;
the OG retains its native TRMNL pixel fonts. Crimson Text supplies native serif typography.

E1004 uses a distinct 1200×1600 portrait art plate: art above, deterministic common/scientific
names and a discreet observation-date inscription below, without divider or metadata block. Six-color conversion preserves neutral
ink/feather shading with black/white Floyd–Steinberg rather than introducing false colored dots.
Portrait-color artwork requires its own review; OG approval is not silently promoted.

## Reproduce the seven-layout offline matrix

```powershell
$candidate = (Get-ChildItem docs/previews/m55-audubon/studio -Recurse -Filter candidate.json | Select-Object -First 1).FullName
python -m backyard_birds render-suite --fixture fixtures/sample_portrait_day.json --output-dir output/m55 --art-preview --preview-candidate $candidate
```

This synthetic fixture has explicit timestamped observations; its rarity and counts are test
data. The suite writes six dashboards, an explicit **technical composition-preview** E1004 plate, a contact sheet
and a deterministic report with dimensions, modes and PNG hashes. Review/sample status stays
in the file/report and preview UI, outside the art itself. `--art-preview` requires an explicit,
identity/hash/style-checked color candidate; it never borrows an OG engraving. It does not approve E1004 artwork,
install a portrait master, update real rotation state, generate images or publish anything.
Without an eligible reviewed master or explicit color preview candidate, the suite reports
`art_unavailable` and an incomplete matrix rather than silently outputting monochrome art.
No original *Birds of America* artwork is included. The new portrait-color master remains pending
scientific/botanical/color/native-preview approval.

```powershell
python -m backyard_birds render --fixture fixtures/sample_portrait_day.json --profile seeed_e1003 --screen backyard --output output/e1003.png
python -m backyard_birds render --fixture fixtures/sample_portrait_day.json --profile seeed_e1004 --screen art_plate --art-preview --preview-candidate $candidate --output output/art.preview.png
```

Drafts require a separate `*.preview.png` name. Cached rendering also accepts the existing
`--data-dir` and `--base-url` options without networking. All unsupported profile/screen pairs
fail before touching output. `sync` remains an explicit read-only acquisition operation;
rendering and rotation never call OpenRouter or spend money.

## Prepare and register an original portrait master

```powershell
python -m backyard_birds plate-prompt "Zonotrichia albicollis" --output output/sparrow-portrait-prompt.json
```

This prepares a disabled-generation prompt for the approved Audubon-inspired direction:
original composition, accurate modern field marks/anatomy, whole bird, suitable botanical
elements, white paper and no model-painted text. It performs no API call. A paid portrait
generation needs its own explicit budgeted job; existing dashboard generation authorization
does not automatically authorize a new color-art campaign. Keep full originals and provider/
license/attribution metadata in the existing persistent studio workflow.

After scientific, rights and native portrait review, register the full-resolution original:

```powershell
python -m backyard_birds plate-import "Zonotrichia albicollis" --master output/sparrow-master.png --review-json output/portrait-review.json --plate-catalog data/portrait-art
```

The review JSON has these required fields (replace the examples with actual review evidence):

```json
{
  "account": "A concise, reviewed and sourced natural-history account.",
  "account_source": "https://example.org/actual-species-account",
  "credit": "Original artwork provenance, provider/job and applicable rights attribution",
  "reviewer": "Actual reviewer",
  "notes": "Anatomy, field marks, rights and native six-color appearance checked",
  "field_marks": true,
  "license_checked": true,
  "native_preview": true,
  "color_review": true,
  "botanical_review": true
}
```

The catalog stores a separately keyed species/profile/style master with its hash, account
source and review. It rejects missing review, low-resolution thumbnails, duplicate installations,
tampered originals, wrong species/profile and pending/rejected status. It never overwrites an
OG candidate. Review metadata must be truthful; the flags are not automatic scientific validation.

## Simulate rotation without hardware

```powershell
python -m backyard_birds render --fixture fixtures/sample_portrait_day.json --profile seeed_e1004 --screen art_plate --plate-catalog data/portrait-art --rotation-state data/e1004.rotation.json --rotation-minutes 20 --at 2026-11-07T16:00:00+00:00 --output output/e1004.png
```

Run another tick at a later aware `--at` instant to simulate elapsed time; choose 15 or 20
minutes. `--device-busy` simulates a refresh in progress. This is a one-shot CLI, not a timer
service, hardware driver or publisher. M6B owns physical portrait mapping, palette calibration,
latency and device-busy delivery; M7 owns the long-running service and device admin UI.

The pool contains unique scientific species keys from `[now − 24h, now)`, normalizing the
known Picoides/Dryobates pubescens alias. Rare status comes from the existing backyard-history
classification and applies only to eligible recent detections. Rare species lead each fair
cycle; repeated clips do not add entries, and ordinary eligible species are not starved.
No eligible reviewed plate means `art_unavailable`; the queue never substitutes an older
historical rarity. No first-observation, age, sex, individual-count or behavior claim is inferred.

Each tick reports `rendered`, `not_due`, `unchanged`, `busy`, `empty`, `stale` or
`art_unavailable`, along with pool/art availability and next-due state. Source age over 30 minutes,
future source time or an explicit stale flag stops rotation. Empty/stale/busy/missing-art ticks
leave the dated last-good PNG and state untouched. State advances only after a completed render;
identical plates and a single-species queue do not refresh repeatedly. UTC slot arithmetic
handles midnight/DST, while captions use the configured local zone. Lost/corrupt derivatives
can be regenerated from verified masters. Separate device output/state paths isolate rotation
from the OG/E1003 dashboards.

## Validation and remaining acceptance

Tests cover native formats and allowed palettes, full-image QR decoding, unchanged OG pixels,
long names without word splitting, empty/stale data, master integrity and independent review,
rare-first fair scheduling, aliases, expiry/future records, DST folds/gaps, midnight, cadence,
missing-art/last-good handling, preview isolation and image recovery. Native previews must
still be reviewed by the owner. No hardware deployment, color calibration, approved new
portrait-color asset or physical-display acceptance is claimed by this implementation.

The original color-art sample and five-method device-conversion comparison are documented in
[Spectra color review](SPECTRA_COLOR.md). The stored account supports details/provenance; it is
not a paragraph on the collectible plate. Accepted E1004 masters require substantial color plus
explicit botanical and color review in addition to field marks, rights and native preview.
