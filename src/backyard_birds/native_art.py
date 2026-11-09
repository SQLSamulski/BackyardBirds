"""Load full masters with verified provenance, never display-size thumbnails."""

import json
from pathlib import Path

from PIL import Image

from backyard_birds.illustrations import IllustrationCatalog, decode_image, digest, species_key


def dashboard_master(name: str, root: Path | None = None) -> Image.Image | None:
    """Honor selected Sunburst cache pointers before older bundled illustration models."""
    if root:
        selected = IllustrationCatalog(root).selected_sunburst(name)
        if selected:
            return decode_image((selected[0] / "generated.original").read_bytes())
    try:
        key = species_key(name)
    except ValueError:
        return None
    bundled = Path(__file__).with_name("assets") / "illustrations"
    try:
        metadata = json.loads((bundled / f"{key}.json").read_text(encoding="utf-8"))
        value = (bundled / f"{key}.original.png").read_bytes()
        if (metadata["status"] == "approved" and metadata["species_key"] == key
                and all(metadata["review"][f] for f in
                        ("field_marks", "license_checked", "native_preview"))
                and digest(value) == metadata["original_sha256"]):
            return decode_image(value)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if root:
        catalog = IllustrationCatalog(root)
        for pointer in ("approved.json", "generated.json"):
            try:
                selected = json.loads((catalog.directory(name) / pointer).read_text("utf-8"))
                directory, metadata = catalog.candidate(name, selected["id"])
                reviewed = metadata["status"] == "approved"
                enabled = (pointer == "generated.json"
                           and selected.get("display_policy") == "owner-enabled-immediate"
                           and metadata["status"] != "rejected"
                           and metadata["generation"].get("input_mode") == "text"
                           and metadata["generation"].get("prompt_version", "").endswith(
                               "full-body"))
                if reviewed or enabled:
                    return decode_image((directory / "generated.original").read_bytes())
            except (OSError, ValueError, KeyError, TypeError):
                continue
    return None


def fit_master(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Remove white paper only; contain the complete subject without cropping anatomy."""
    from PIL import ImageOps

    if max(image.size) < 800 or min(image.size) < 500:
        raise ValueError("A full-resolution artwork master is required")
    source = image.convert("RGB")
    bounds = source.convert("L").point(lambda value: 255 if value < 245 else 0).getbbox()
    if bounds:
        source = source.crop(bounds)
    fitted = ImageOps.contain(source, (size[0] - 40, size[1] - 40), Image.Resampling.LANCZOS)
    plate = Image.new("RGB", size, "white")
    plate.paste(fitted, ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2))
    return plate
