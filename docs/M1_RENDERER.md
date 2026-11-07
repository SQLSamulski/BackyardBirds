# M1 offline Backyard renderer

From the repository root, with Python 3.12+:

```sh
python -m venv .venv
# PowerShell: .venv\Scripts\Activate.ps1
# POSIX: source .venv/bin/activate
python -m pip install -e ".[dev]"
ruff check .
pytest -q
python -m backyard_birds render --screen backyard --fixture fixtures/sample_day.json --output output/backyard.png
```

![Native 800 by 480 sample Backyard screen](previews/backyard.png)

View at 100% (800 × 480), without browser enlargement. This is a genuine mode-`1` PNG, drawn directly at device resolution. Text, separators, activity bars and QR use solid black and white pixels without dithering. Hardware readability and phone scanning remain owner acceptance checks.

The fixture loader validates the synthetic flag, date, timezone, names, HTTP(S) QR target, nonnegative counts and 24-bin total before rendering. Rendering uses immutable display records. Artwork, typography and QR encoding are separate small modules. Neither loading nor rendering imports a client or connects to an external service. Invalid input or an excessively long QR URL returns a CLI error before overwriting an existing image.

The 131 events represent model-classified sounds, not individual birds. The 24 bars preserve the supplied array order; zero bins are blank and the maximum is labeled 24 events/hour. The fixture supplies no timestamp or definition of each bin's clock hour. Consequently this sample labels its date, “fixture order,” and “sample date only.” It makes no rolling-window or midnight/DST aggregation claim. Time-aware acquisition and aggregation belong to later milestones.

The QR is encoded from `qr_target` verbatim. The sample uses `http://example.invalid/ui/detections/example-12345`, which is deliberately non-resolving. A real ZXing reader decodes the **finished screen** to that exact URL in tests. The code has medium error correction, integer modules of at least three pixels, and a four-module white quiet zone. URLs that cannot fit legibly are rejected. No live route is claimed or contacted.

Visual compromises:

- The generic perched bird schematic is explicitly marked **ART PLACEHOLDER**. It is not an identifying Northern Flicker engraving. No final or generated artwork is approved by this milestone.
- The revised layout follows the owner-supplied updated Backyard mock: title/house/statistics header, featured bird at left, recently heard and backyard rarity at right, activity and QR in the lower band. The 24-bin chart stays solid black rather than copying the mock's grayscale cells.
- The mock's QR would be roughly 60 pixels wide when its whole screen is reduced to 800 pixels. The actual fixture QR is 123 × 123 including its quiet zone. Reserving that space requires a taller lower band and a shorter featured panel than the mock. Decorative thumbnail birds are deferred; all three recent names and times remain readable.
- The header uses a **HOUSE STUDY**, cropped from the owner-supplied updated mock. It is a provisional illustration, not an approved standalone asset or a fresh generation job. A missing/unreadable study produces a labeled house-art placeholder. The original house photograph is not committed or uploaded. See [asset provenance](../src/backyard_birds/assets/README.md).
- Main copy uses 17–31 px text and the title 38 px. Constrained labels use 14 px. Long content shrinks to a 14 px floor and then gains an ellipsis to preserve the grid. The supplied fact and bird names fit in full, as verified in a renderer-level test.
- Recently heard shows up to three entries; the rare-find section shows one. “Infrequent here” describes backyard history, without a conservation-rarity claim.
- Bundled Crimson Text serif/italic and Liberation Sans fonts make typography independent of installed system fonts. Their original SIL OFL licenses ship in the package.

Validation: `ruff check .` passes; `pytest -q` passes 26 tests, including the original scaffold checks. Tests cover PNG encoding, exact dimensions/mode, deterministic bytes, full-screen QR decoding, quiet zones, no-network CLI execution, deliberate bird and house fallbacks, complete fixture text, empty/zero data, long text, chart order/scale, malformed input and preservation of existing output after input errors.

Implementation files: `src/backyard_birds/{__main__,fixture,typography,qr,artwork,renderer}.py`, bundled font and provisional house assets, `pyproject.toml`, `tests/test_renderer.py`, `README.md`, this note and `docs/previews/backyard.png`. No integrations or account settings are changed. M2 is gated on owner review of this preview.

The target remains 800 × 480, consistent with the repository and [TRMNL OG's official specification](https://trmnl.com/products/og/spec-sheet). An 800 × 400 crop would remove 80 rows, including required footer/QR content; the PNG must be displayed at its full native size. The mock is a layout reference, not evidence that all its fine text and ornamental detail will remain legible on hardware.
