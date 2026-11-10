"""Local, lossless Seeed handoff files; no firmware, network or device writes."""

import io
import json
import struct
from pathlib import Path

from PIL import Image

from backyard_birds.illustrations import digest
from backyard_birds.profiles import validate_output
from backyard_birds.spectra import packed_pixels, write_bmp4


def gray_bmp4(image: Image.Image) -> bytes:
    """Indexed BI_RGB with sixteen grays, black=0 and white=15; not panel opcodes."""
    validate_output(image, "seeed_e1003")
    width, height = image.size
    raw = image.tobytes()
    packed = bytes((raw[i]//17 << 4) | raw[i+1]//17 for i in range(0, len(raw), 2))
    row_bytes = width//2
    stride = (row_bytes+3)//4*4
    offset = 118
    header = struct.pack("<2sIHHI", b"BM", offset+stride*height, 0, 0, offset)
    header += struct.pack("<IiiHHIIiiII", 40, width, height, 1, 4, 0, stride*height,
                          2835, 2835, 16, 0)
    palette = b"".join(bytes((i*17, i*17, i*17, 0)) for i in range(16))
    rows = b"".join(packed[y*row_bytes:(y+1)*row_bytes]+b"\0"*(stride-row_bytes)
                    for y in range(height-1, -1, -1))
    return header+palette+rows


def export_seeed(source: Path, profile: str, output: Path, *, execute: bool = False) -> dict:
    """Validate first; publish an immutable local bundle only with explicit execution.

    Export is not display delivery or approval. Deliberately has no credentials, URLs,
    cadence, freshness claim or automatic use of the files by another process.
    """
    if profile not in {"seeed_e1003", "seeed_e1004"}:
        raise ValueError("Seeed export requires an E1003 or E1004 profile")
    data = source.read_bytes()
    with Image.open(io.BytesIO(data)) as opened:
        if opened.format != "PNG":
            raise ValueError("Seeed export requires a native PNG")
        opened.load()
        validate_output(opened, profile)
        image = opened.copy()
    # E1004's exact index-to-color map matters, even if all used RGB colors look valid.
    if profile == "seeed_e1004":
        packed_pixels(image)
    fingerprint = digest(data)
    folder = output / f"{profile}-{fingerprint}"
    if source.resolve().is_relative_to(output.resolve()):
        raise ValueError("Keep export output separate from its input directory")
    report = {"schema": 1, "profile": profile, "source_sha256": fingerprint,
              "size": list(image.size), "orientation": "landscape" if profile == "seeed_e1003"
              else "portrait", "format": "4bpp BI_RGB indexed BMP", "device_tested": False,
              "delivery_ready": False, "approval": "not assessed by export",
              "state": "dry_run", "bundle": str(folder)}
    if not execute:
        return report
    # No overwrites or shared mutable current pointer; consumers must deliberately choose a bundle.
    if folder.exists():
        manifest = json.loads((folder / "manifest.json").read_text("utf-8"))
        expected = report | {"state": "exported", "files": manifest.get("files")}
        if manifest != expected or set(manifest["files"] or ()) != {"image.png", "image.bmp"}:
            raise ValueError("Existing export metadata differs; retain it for inspection")
        for name, sha in manifest["files"].items():
            if name not in {"image.png", "image.bmp"} or digest((folder/name).read_bytes()) != sha:
                raise ValueError("Existing export is corrupt; retain it for inspection")
        return manifest | {"state": "unchanged"}
    output.mkdir(parents=True, exist_ok=True)
    # mkdir(exist_ok=False) is an exclusive per-source lock. Incomplete bundles are never promoted.
    stage = folder.with_name(folder.name+".staging")
    stage.mkdir()
    try:
        (stage / "image.png").write_bytes(data)
        if profile == "seeed_e1003":
            (stage / "image.bmp").write_bytes(gray_bmp4(image))
        else:
            write_bmp4(image, stage / "image.bmp")
        with Image.open(stage / "image.bmp") as decoded:
            if decoded.size != image.size or decoded.convert("RGB").tobytes() != (
                    image.convert("RGB").tobytes()):
                raise ValueError("BMP round-trip changed native pixels")
        report.update(state="exported", files={name: digest((stage/name).read_bytes())
                                              for name in ("image.png", "image.bmp")})
        (stage / "manifest.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
        stage.rename(folder)
        return report
    finally:
        if stage.exists():
            # Only these three files in our newly created staging directory may be removed.
            for name in ("image.png", "image.bmp", "manifest.json"):
                (stage/name).unlink(missing_ok=True)
            stage.rmdir()
