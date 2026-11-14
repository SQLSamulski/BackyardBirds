"""Explicitly export existing species artwork as color WebP for Home Assistant.

Never auto-publish generated art, create images via AI, or copy recordings.
"""

import argparse
import re
from pathlib import Path

from PIL import Image, ImageOps

KEY = re.compile(r"^[a-z]+(?:-[a-z]+)?_[a-z]+(?:-[a-z]+)?$")


def export_illustrations(source: Path, destination: Path, *, width: int = 960) -> list[str]:
    """Prefer original color masters; use native derivatives only as a fallback."""
    if not source.is_dir():
        raise ValueError("Source artwork folder does not exist")
    if not 240 <= width <= 2400:
        raise ValueError("Invalid web output width")
    selected = {}
    for path in sorted(source.glob("*.png")):
        name = path.stem
        is_original = name.endswith(".original")
        key = name.removesuffix(".original")
        if KEY.fullmatch(key) and (key not in selected or is_original):
            selected[key] = path
    destination.mkdir(parents=True, exist_ok=True)
    exported = []
    for key, path in sorted(selected.items()):
        with Image.open(path) as image:
            if getattr(image, "n_frames", 1) != 1 or image.width * image.height > 20_000_000:
                raise ValueError("Invalid image source")
            rgb = ImageOps.exif_transpose(image).convert("RGB")
            fitted = ImageOps.contain(rgb, (width, width), Image.Resampling.LANCZOS)
            target = destination / (key + ".webp")
            temp = destination / ("." + key + ".tmp")
            fitted.save(temp, format="WEBP", quality=88, method=4)
            temp.replace(target)
            exported.append(key)
    return exported


def export_house(source: Path, destination: Path) -> None:
    """Reuse existing property engraving; never fabricate a different house."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        resized = ImageOps.contain(rgb, (700, 420), Image.Resampling.LANCZOS)
        resized.save(destination, format="WEBP", quality=86, method=4)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--house", type=Path)
    args = parser.parse_args()
    names = export_illustrations(args.source_dir, args.output_dir / "birds")
    if args.house:
        export_house(args.house, args.output_dir / "house.webp")
    print("Exported " + str(len(names)) + " species: " + ", ".join(names))


if __name__ == "__main__":
    main()
