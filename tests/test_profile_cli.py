"""Public offline commands are reproducible and cannot silently spend or publish."""

import io
import json
import sys

import httpx
import pytest
from PIL import Image

from backyard_birds.__main__ import main


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["backyard_birds", *map(str, args)])
    main()


def test_suite_is_offline_and_reproducible(tmp_path, monkeypatch):
    from backyard_birds.art_plate import ART_STYLE, art_prompt
    from backyard_birds.illustrations import IllustrationCatalog

    def forbidden(*args, **kwargs):
        raise AssertionError("Offline command contacted a provider or LAN")
    monkeypatch.setattr(httpx, "Client", forbidden)
    studio = IllustrationCatalog(tmp_path / "studio")
    buffer = io.BytesIO()
    Image.new("RGB", (1024, 1536), (150, 90, 40)).save(buffer, format="PNG")
    name = "Zonotrichia albicollis"
    identifier = studio.add_candidate(name, buffer.getvalue(), generation={
        "input_mode": "text", "prompt": art_prompt(name), "prompt_version": ART_STYLE})
    candidate, _ = studio.candidate(name, identifier)
    output = tmp_path / "suite"
    args = ("render-suite", "--fixture", "fixtures/sample_portrait_day.json", "--output-dir",
            output, "--plate-catalog", tmp_path / "plates", "--art-preview",
            "--preview-candidate", candidate / "candidate.json")
    run(monkeypatch, *args)
    report = (output / "report.json").read_bytes()
    data = json.loads(report)
    assert len(data["images"]) == 7
    assert not list(output.glob("*.rotation.json"))
    run(monkeypatch, *args)
    assert (output / "report.json").read_bytes() == report


def test_prompt_only_prepares_disabled_job(tmp_path, monkeypatch):
    output = tmp_path / "prompt.json"
    run(monkeypatch, "plate-prompt", "Zonotrichia albicollis", "--output", output)
    assert json.loads(output.read_text("utf-8"))["generation_enabled"] is False


def test_unsupported_pair_leaves_output_untouched(tmp_path, monkeypatch):
    output = tmp_path / "page.png"
    output.write_bytes(b"last-good")
    with pytest.raises(SystemExit) as error:
        run(monkeypatch, "render", "--fixture", "fixtures/sample_portrait_day.json",
            "--profile", "seeed_e1004", "--screen", "activity", "--output", output)
    assert error.value.code == 2 and output.read_bytes() == b"last-good"
