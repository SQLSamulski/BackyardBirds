"""Foreground runner and read-only artifact server; no home-LAN dependencies."""

import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from backyard_birds.frame_server import FrameServer
from backyard_birds.illustrations import digest
from backyard_birds.terminus import TerminusClient
from backyard_birds.terminus_service import load_config, run, run_lock


def test_frame_server_only_serves_hash_checked_pngs(tmp_path):
    from test_terminus import png

    data = png()
    (tmp_path / f"{digest(data)}.png").write_bytes(data)
    (tmp_path / "credentials.json").write_text('very private test value')
    (tmp_path / ('a'*64+'.png')).write_bytes(b"wrong content")
    with FrameServer(tmp_path, "127.0.0.1", 0) as server, httpx.Client(trust_env=False) as client:
        base = f"http://127.0.0.1:{server.server.server_address[1]}"
        response = client.get(base+f"/frames/{digest(data)}.png")
        assert response.status_code == 200 and response.content == data
        assert response.headers["Content-Type"] == "image/png"
        for path in ('/', '/credentials.json', '/frames/../credentials.json',
                     '/frames/'+('a'*64)+'.png', f'/frames/{digest(data)}.png?secret=x'):
            assert client.get(base+path).status_code == 404


def test_one_shot_runner_syncs_and_hands_off_without_duplicate_resources(tmp_path, monkeypatch):
    from test_og_refresh import NOW, manifest, service_config
    from test_terminus import ORIGIN, FakeTerminus

    import backyard_birds.terminus_service as module

    directory, state = tmp_path / "render", tmp_path / "state"
    manifest(directory)
    server = FakeTerminus()
    for path in directory.glob("*.png"):
        server.frame(path.read_bytes())
    credentials = tmp_path / "credentials.json"
    credentials.write_text(json.dumps({"access_token": "FAKE-JWT-SECRET"}))
    config = service_config() | {"credentials_file": credentials,
                                "listen_host": "127.0.0.1", "listen_port": 8765}

    def fake_frame_server(frames, host, port, *, ha_json, ha_token):
        assert (frames, host, port) == (state / "frames", "127.0.0.1", 8765)
        assert ha_json == directory / "ha-summary.json"
        assert ha_token is None
        return nullcontext()

    with httpx.Client(transport=httpx.MockTransport(server.handler)) as transport:
        client = TerminusClient(ORIGIN, credentials, client=transport)
        monkeypatch.setattr(module, "TerminusClient", lambda *a: client)
        monkeypatch.setattr(module, "FrameServer", fake_frame_server)
        monkeypatch.setattr(module, "collect", lambda *a: True)
        monkeypatch.setattr(module, "datetime", SimpleNamespace(now=lambda tz: NOW))
        run(config, tmp_path / "data", directory, state, execute=True, once=True)
        saved = json.loads((state / "terminus.json").read_text())
        assert saved["schedule"]["observed"]["id"] == 7
        assert saved["resources"]["bound"]
        assert not (state / "terminus.lock").exists()
        run(config, tmp_path / "data", directory, state, execute=True, once=True)
        assert len(server.screens) == 2
        health = json.loads((state / "health.json").read_text())
        assert health["state"] == "cooldown" and not health["physical_refresh_verified"]
        before = (state / "terminus.json").read_bytes()

        def no_collection(*args):
            pytest.fail("Paused worker must not collect or publish")

        monkeypatch.setattr(module, "collect", no_collection)
        run(config, tmp_path / "data", directory, state, execute=True, once=True,
            controls=lambda: {"paused": True})
        assert json.loads((state / "health.json").read_text())["state"] == "paused"
        assert (state / "terminus.json").read_bytes() == before


def test_state_lock_and_disabled_runner_prevent_side_effects(tmp_path, monkeypatch, capsys):
    import backyard_birds.terminus_service as module

    def forbidden(*args, **kwargs):
        pytest.fail("Disabled service must not touch network or source")

    monkeypatch.setattr(module, "collect", forbidden)
    monkeypatch.setattr(module, "TerminusClient", forbidden)
    run({"enabled": False}, tmp_path, tmp_path, tmp_path / "state", execute=True, once=True)
    assert json.loads(capsys.readouterr().out)["state"] == "disabled"
    assert not (tmp_path / "state").exists()
    with run_lock(tmp_path / "state"):
        with pytest.raises(FileExistsError), run_lock(tmp_path / "state"):
            pass
        assert (tmp_path / "state/terminus.lock").exists()
    assert not (tmp_path / "state/terminus.lock").exists()


def test_config_paths_and_invalid_intervals(tmp_path):
    config = json.loads(Path("config/terminus.example.json").read_text())
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    loaded = load_config(path)
    assert loaded["credentials_file"] == tmp_path / "terminus-credentials.json"
    config["poll_seconds"] = 0
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="poll_seconds"):
        load_config(path)
