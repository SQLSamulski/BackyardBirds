"""Color WebP conversion from existing drawings is deterministic and offline."""

from pathlib import Path

from PIL import Image

from backyard_birds.ha_art_export import export_house, export_illustrations


def test_export_prefers_original(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    Image.new("RGB", (70, 70), (10, 10, 10)).save(src / "colaptes_auratus.png")
    Image.new("RGB", (140, 140), (190, 110, 70)).save(
        src / "colaptes_auratus.original.png"
    )
    selected = export_illustrations(src, tmp_path / "out")
    assert selected == ["colaptes_auratus"]
    with Image.open(tmp_path / "out/colaptes_auratus.webp") as image:
        assert image.format == "WEBP"
        assert image.getpixel((0, 0))[0] > 100


def test_export_house(tmp_path: Path):
    source = tmp_path / "house.png"
    Image.new("RGB", (1200, 600), "white").save(source)
    target = tmp_path / "house.webp"
    export_house(source, target)
    with Image.open(target) as image:
        assert image.width <= 700 and image.height <= 420
