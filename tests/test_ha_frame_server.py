"""The optional HA data feed must remain token-gated."""

import json
from pathlib import Path

import httpx

from backyard_birds.frame_server import FrameServer


def test_optional_header_gate_and_missing_data(tmp_path: Path):
    token = "a" * 36
    summary = tmp_path / "ha-summary.json"
    summary.write_text(json.dumps({"schema": 1}), encoding="utf-8")
    with FrameServer(tmp_path, "127.0.0.1", 0, ha_json=summary, ha_token=token) as server:
        url = "http://127.0.0.1:" + str(server.server.server_port) + "/ha/summary.json"
        with httpx.Client(trust_env=False) as client:
            assert client.get(url).status_code == 403
            headers = {"X-Backyard-Token": token}
            response = client.get(url, headers=headers)
            assert response.status_code == 200
            assert response.json()["schema"] == 1
            summary.unlink()
            assert client.get(url, headers=headers).status_code == 503


def test_disabled_feed(tmp_path: Path):
    with FrameServer(tmp_path, "127.0.0.1", 0) as server:
        url = "http://127.0.0.1:" + str(server.server.server_port) + "/ha/summary.json"
        with httpx.Client(trust_env=False) as client:
            assert client.get(url).status_code == 404
