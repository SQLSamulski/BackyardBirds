"""Owner-selected Sparrow remains reproducible from the accepted Sunburst master."""

from pathlib import Path

import pytest

from backyard_birds.artwork import bundled_illustration
from backyard_birds.illustrations import IllustrationCatalog, derivative
from backyard_birds.missing_art import ensure_engraving

NAME = "Zonotrichia albicollis"
ASSETS = Path(__file__).parents[1] / "src/backyard_birds/assets/illustrations"


@pytest.mark.parametrize("style", ["threshold", "floyd-steinberg"])
def test_bundled_sunburst_matches_accepted_original(style):
    image, label = bundled_illustration(NAME, ink_style=style)
    expected = derivative((ASSETS / "zonotrichia_albicollis.original.png").read_bytes(),
                          size=(386, 340), ink_style=style)
    assert image.size == (386, 340) and image.mode == "1"
    assert image.tobytes() == expected.tobytes()
    assert label == "Reviewed illustration"


def test_selected_sunburst_requires_no_key_budget_or_generation(tmp_path):
    assert ensure_engraving(NAME, IllustrationCatalog(tmp_path), {}) == "cached"


def test_default_floyd_hero_uses_more_of_its_slot_and_retains_white_margin():
    from backyard_birds.config import DEFAULT_INK_STYLE

    assert DEFAULT_INK_STYLE == "floyd-steinberg"
    image, _ = bundled_illustration(NAME, ink_style=DEFAULT_INK_STYLE)
    bounds = image.convert("L").point(lambda p: 255 - p).getbbox()
    assert bounds[0] >= 8 and bounds[1] >= 8
    assert bounds[2] <= 378 and bounds[3] <= 332
    assert bounds[2] - bounds[0] >= 360 and bounds[3] - bounds[1] >= 300
