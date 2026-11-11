"""No LAN, cloud credentials, or physical device required for delivery contracts."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from PIL import Image

from backyard_birds.publisher import load_config, publish

NOW = datetime(2026, 11, 9, 20, tzinfo=UTC)
HOOK = "https://trmnl.com/api/plugin_settings/example/image?token=PRIVATE"


def setup(tmp_path):
    directory = tmp_path / "render"
    directory.mkdir()
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"enabled": True, "webhooks": {"backyard": HOOK}}))
    config = load_config(config_file)
    image = directory / "backyard.png"
    Image.new("1", (800, 480), 1).save(image)
    manifest(directory)
    return config, directory, tmp_path / "state"


def manifest(directory, **changes):
    status = {"state": "fresh", "as_of": NOW.isoformat(), "images": {
        "backyard": hashlib.sha256((directory / "backyard.png").read_bytes()).hexdigest()}}
    status.update(changes)
    (directory / "status.json").write_text(json.dumps(status))


def test_dry_run_and_disabled_never_connect_or_create_state(tmp_path):
    config, directory, state = setup(tmp_path)
    assert publish(config, directory, state, now=NOW)["state"] == "dry_run"
    assert not state.exists()
    assert publish({"enabled": False}, Path("missing"), state, execute=True)["state"] == "disabled"


def test_upload_bytes_deduplicate_and_keep_secrets_out_of_state(tmp_path):
    config, directory, state = setup(tmp_path)
    calls = []

    def handler(request):
        calls.append(request)
        assert request.method == "POST"
        assert request.headers["Content-Type"] == "image/png"
        assert request.content == (directory / "backyard.png").read_bytes()
        return httpx.Response(200, text="PRIVATE upstream content")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert publish(config, directory, state, execute=True, now=NOW,
                       client=client)["screens"]["backyard"] == "uploaded"
        assert publish(config, directory, state, execute=True, now=NOW,
                       client=client)["screens"]["backyard"] == "unchanged"
    assert len(calls) == 1
    assert not (state / "publish.lock").exists()
    assert not any("PRIVATE" in p.read_text() for p in state.glob("*.json"))
    assert next(state.glob("*.png")).read_bytes() == (directory / "backyard.png").read_bytes()


@pytest.mark.parametrize("code", [302, 401, 422, 429, 500])
def test_failed_upload_keeps_last_good_and_reserves_cooldown(tmp_path, code):
    config, directory, state = setup(tmp_path)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200 if len(calls) == 1 else code,
                              headers={"location": "https://evil.invalid/PRIVATE"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        publish(config, directory, state, execute=True, now=NOW, client=client)
        before = next(state.glob("*.png")).read_bytes()
        Image.new("1", (800, 480), 0).save(directory / "backyard.png")
        manifest(directory)
        assert publish(config, directory, state, execute=True, now=NOW,
                       client=client)["screens"]["backyard"] == "cooldown"
        report = publish(config, directory, state, execute=True,
                         now=NOW+timedelta(minutes=5), client=client)
        assert report["state"] == "failed"
        assert next(state.glob("*.png")).read_bytes() == before
        assert publish(config, directory, state, execute=True, now=NOW+timedelta(minutes=6),
                       client=client)["screens"]["backyard"] == "cooldown"
    assert len(calls) == 2  # No redirect following or paid/unbounded retries.


def test_ambiguous_timeout_not_retried_and_other_screen_isolated(tmp_path):
    config, directory, state = setup(tmp_path)
    config["webhooks"]["activity"] = HOOK.replace("example", "activity")
    (directory / "activity.png").write_bytes((directory / "backyard.png").read_bytes())
    value = json.loads((directory / "status.json").read_text())
    value["images"]["activity"] = value["images"]["backyard"]
    (directory / "status.json").write_text(json.dumps(value))

    def handler(request):
        if "example" in request.url.path:
            raise httpx.ReadTimeout("PRIVATE URL", request=request)
        return httpx.Response(200)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = publish(config, directory, state, execute=True, now=NOW, client=client)
    assert result == {"state": "failed", "screens": {
        "backyard": "network_error", "activity": "uploaded"}}


@pytest.mark.parametrize("changes", [{"state": "stale"},
    {"as_of": (NOW-timedelta(hours=2)).isoformat()},
    {"as_of": (NOW+timedelta(minutes=6)).isoformat()}, {"images": {"backyard": "wrong"}},
    {"artwork": "unavailable"}])
def test_incomplete_stale_or_mismatched_generation_fails_closed(tmp_path, changes):
    config, directory, state = setup(tmp_path)
    manifest(directory, **changes)
    with pytest.raises(ValueError):
        publish(config, directory, state, execute=True, now=NOW)
    assert not state.exists()


def test_wrong_native_format_and_concurrent_run_rejected(tmp_path):
    config, directory, state = setup(tmp_path)
    Image.new("RGB", (800, 480), "white").save(directory / "backyard.png")
    manifest(directory)
    with pytest.raises(ValueError):
        publish(config, directory, state, now=NOW)
    Image.new("1", (800, 480), 1).save(directory / "backyard.png")
    manifest(directory)
    state.mkdir()
    (state / "publish.lock").touch()
    with pytest.raises(FileExistsError):
        publish(config, directory, state, execute=True, now=NOW,
                client=httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail())))


@pytest.mark.parametrize("url", ["http://trmnl.com/token", "https://evil.invalid/token",
    "https://trmnl.com.evil.invalid/token", "https://user:secret@trmnl.com/token",
    "https://trmnl.com:444/token", "https://trmnl.com/token#secret"])
def test_secret_config_validates_destination_without_echoing_it(tmp_path, url):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"enabled": True, "webhooks": {"backyard": url}}))
    with pytest.raises(ValueError) as exc:
        load_config(path)
    assert url not in str(exc.value)


@pytest.mark.parametrize("header", ["1200", "Mon, 09 Nov 2026 20:20:00 GMT"])
def test_retry_after_survives_the_normal_cooldown(tmp_path, header):
    config, directory, state = setup(tmp_path)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": header})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        publish(config, directory, state, execute=True, now=NOW, client=client)
        result = publish(config, directory, state, execute=True,
                         now=NOW+timedelta(minutes=6), client=client)
    assert result == {"state": "deferred", "screens": {"backyard": "cooldown"}}
    assert len(calls) == 1


def test_ambiguous_failure_does_not_claim_remote_image_is_unchanged(tmp_path):
    config, directory, state = setup(tmp_path)
    original = (directory / "backyard.png").read_bytes()
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 2:
            raise httpx.ReadTimeout("ambiguous acceptance", request=request)
        return httpx.Response(200)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        publish(config, directory, state, execute=True, now=NOW, client=client)
        Image.new("1", (800, 480), 0).save(directory / "backyard.png")
        manifest(directory)
        publish(config, directory, state, execute=True, now=NOW+timedelta(minutes=5), client=client)
        (directory / "backyard.png").write_bytes(original)
        manifest(directory)
        result = publish(config, directory, state, execute=True,
                         now=NOW+timedelta(minutes=10), client=client)
    assert len(calls) == 3
    assert result["screens"]["backyard"] == "uploaded"


def test_cli_is_dry_run_unless_explicit_and_invalid_input_hides_secrets(
        tmp_path, monkeypatch, capsys):
    import sys
    from types import SimpleNamespace

    from backyard_birds.__main__ import main

    monkeypatch.setattr("backyard_birds.publisher.datetime", SimpleNamespace(now=lambda tz: NOW))

    _, directory, state = setup(tmp_path)
    argv = ["birds", "publish-og", "--config", str(tmp_path / "config.json"),
            "--render-dir", str(directory), "--state-dir", str(state)]
    monkeypatch.setattr(sys, "argv", argv)
    main()
    assert json.loads(capsys.readouterr().out)["state"] == "dry_run"
    assert not state.exists()
    (tmp_path / "config.json").write_text(json.dumps({
        "enabled": True, "webhooks": {"backyard": "https://user:PRIVATE@trmnl.com/token"}}))
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "PRIVATE" not in capsys.readouterr().err


def test_duplicate_hooks_and_unexpected_screens_rejected(tmp_path):
    path = tmp_path / "config.json"
    for hooks in ({"backyard": HOOK, "activity": HOOK}, {"art_plate": HOOK}):
        path.write_text(json.dumps({"enabled": True, "webhooks": hooks}))
        with pytest.raises(ValueError):
            load_config(path)
