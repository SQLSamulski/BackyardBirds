"""Explicit native output contracts; the legacy OG renderer is unchanged."""

from dataclasses import dataclass

from PIL import Image

from backyard_birds.spectra import CODES, PALETTE


@dataclass(frozen=True)
class DisplayProfile:
    name: str
    size: tuple[int, int]
    screens: tuple[str, ...]


DASHBOARDS = ("backyard", "activity", "field_guide")
PROFILES = {
    "trmnl_og": DisplayProfile("trmnl_og", (800, 480), DASHBOARDS),
    "seeed_e1003": DisplayProfile("seeed_e1003", (1872, 1404), DASHBOARDS),
    "seeed_e1004": DisplayProfile("seeed_e1004", (1200, 1600), ("art_plate",)),
}
SIX_COLORS = PALETTE


def grayscale(image: Image.Image) -> Image.Image:
    """Exactly sixteen permitted tone values, including pure paper and ink."""
    return image.convert("L").point(lambda value: round(value / 17) * 17)


def six_color(image: Image.Image) -> Image.Image:
    from backyard_birds.spectra import quantize

    return quantize(image)


def validate_output(image: Image.Image, profile: str) -> None:
    selected = PROFILES[profile]
    if image.size != selected.size:
        raise ValueError("Incorrect native display dimensions")
    if profile == "trmnl_og":
        if image.mode != "1":
            raise ValueError("OG requires true 1-bit output")
    elif profile == "seeed_e1003":
        if image.mode != "L" or any(value % 17 for value in image.tobytes()):
            raise ValueError("E1003 requires sixteen-level grayscale")
    elif image.mode != "P" or not set(image.tobytes()) <= set(CODES) or not {
            color for _, color in image.convert("RGB").getcolors(image.width*image.height)
    } <= set(SIX_COLORS):
        raise ValueError("E1004 requires the six-color palette")
