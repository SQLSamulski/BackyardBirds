"""Host-side handoff preserves pixels and never implies actual device delivery."""

import json

import pytest
from PIL import Image

from backyard_birds.seeed_export import export_seeed
from backyard_birds.spectra import quantize


def source_png(tmp_path, profile):
    if profile == "seeed_e1003":
        image = Image.new("L", (1872, 1404), 255)
        # All sixteen grays at both scanline ends expose palette, row and nibble reversal.
        for x in range(16):
            image.putpixel((x, 0), x*17)
            image.putpixel((1871-x, 1403), x*17)
    else:
        image = quantize(Image.new("RGB", (1200, 1600), "white"))
        for x, code in enumerate((0, 2, 6, 11, 13, 15)):
            image.putpixel((x, 0), code)
            image.putpixel((1199-x, 1599), code)
    path = tmp_path / "source.png"
    image.save(path)
    return path, image


@pytest.mark.parametrize("profile", ["seeed_e1003", "seeed_e1004"])
def test_native_bmp_roundtrip_and_idempotent_export(tmp_path, profile):
    source, image = source_png(tmp_path, profile)
    output = tmp_path / "handoff"
    dry = export_seeed(source, profile, output)
    assert dry["state"] == "dry_run" and not output.exists()
    report = export_seeed(source, profile, output, execute=True)
    assert report["state"] == "exported"
    assert not report["delivery_ready"] and not report["device_tested"]
    folder = output / f"{profile}-{report['source_sha256']}"
    value = (folder / "image.bmp").read_bytes()
    assert int.from_bytes(value[28:30], "little") == 4
    assert len(value) == (image.width//2+3)//4*4*image.height+118
    with Image.open(folder / "image.bmp") as bmp:
        assert bmp.convert("RGB").tobytes() == image.convert("RGB").tobytes()
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    assert export_seeed(source, profile, output, execute=True)["state"] == "unchanged"
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
    assert json.loads((folder / "manifest.json").read_text()) == report


@pytest.mark.parametrize("case", ["empty", "wrong_size", "wrong_gray", "palette_alias"])
def test_bad_inputs_never_create_output(tmp_path, case):
    profile = "seeed_e1004" if case == "palette_alias" else "seeed_e1003"
    source, image = source_png(tmp_path, profile)
    if case == "empty":
        source.write_bytes(b"")
    elif case == "wrong_size":
        image.resize((10, 10)).save(source)
    elif case == "wrong_gray":
        image.putpixel((0, 0), 123)
        image.save(source)
    else:
        # Used colors still look valid, but indices no longer encode the specified E6 colors.
        palette = image.getpalette()
        palette[3:6] = [10, 20, 30]  # Unused index: profile check alone cannot catch it.
        palette[6:9] = [255, 255, 255]  # Used green code wrongly maps to valid white.
        image.putpalette(palette)
        image.save(source)
    output = tmp_path / "handoff"
    with pytest.raises((ValueError, OSError)):
        export_seeed(source, profile, output, execute=True)
    assert not output.exists()


def test_failed_export_retains_previous_bundle(tmp_path, monkeypatch):
    source, image = source_png(tmp_path, "seeed_e1004")
    output = tmp_path / "handoff"
    previous = export_seeed(source, "seeed_e1004", output, execute=True)
    old = {str(p.relative_to(output)): p.read_bytes() for p in output.rglob("*") if p.is_file()}
    image.putpixel((20, 20), 15)
    image.save(source)

    def fail(*args):
        raise OSError("simulated disk failure")

    monkeypatch.setattr("backyard_birds.seeed_export.write_bmp4", fail)
    with pytest.raises(OSError, match="simulated disk failure"):
        export_seeed(source, "seeed_e1004", output, execute=True)
    assert {str(p.relative_to(output)): p.read_bytes() for p in output.rglob("*")
            if p.is_file()} == old
    assert previous["state"] == "exported"


def test_corrupt_existing_bundle_is_not_silently_reused(tmp_path):
    source, _ = source_png(tmp_path, "seeed_e1003")
    output = tmp_path / "handoff"
    report = export_seeed(source, "seeed_e1003", output, execute=True)
    folder = output / f"seeed_e1003-{report['source_sha256']}"
    (folder / "image.bmp").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="corrupt"):
        export_seeed(source, "seeed_e1003", output, execute=True)
    assert (folder / "image.bmp").read_bytes() == b"corrupt"


def test_export_cli_defaults_to_no_writes(tmp_path, monkeypatch, capsys):
    from backyard_birds.__main__ import main

    source, _ = source_png(tmp_path, "seeed_e1003")
    output = tmp_path / "handoff"
    monkeypatch.setattr("sys.argv", ["backyard-birds", "export-seeed", "--input", str(source),
        "--profile", "seeed_e1003", "--output-dir", str(output)])
    main()
    assert json.loads(capsys.readouterr().out)["state"] == "dry_run"
    assert not output.exists()
