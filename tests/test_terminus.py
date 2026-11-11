"""Stateful official-API contract simulation; no actual credentials, LAN or device."""

import io
import json
from copy import deepcopy

import httpx
import pytest
from PIL import Image

from backyard_birds.illustrations import digest
from backyard_birds.terminus import TerminusClient, TerminusError, local_origin

ORIGIN = "http://127.0.0.1:2300"


def png(mark=0):
    image = Image.new("1", (800, 480), 1)
    image.putpixel((mark, 0), 0)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class FakeTerminus:
    def __init__(self):
        self.device = {"id": 42, "model_id": 11, "width": 800, "height": 480,
                       "refresh_rate": 300, "playlist_id": 9, "api_key": "FAKE-DEVICE-SECRET"}
        self.screens = {}
        self.images = {}
        self.frames = {}
        self.playlists = {9: {"id": 9, "name": "original", "label": "Original",
                              "mode": "automatic", "items": [], "current_item_id": None}}
        self.requests = []
        self.corrupt = False
        self.timeout_create = False

    def handler(self, request):
        method, path = request.method, request.url.path
        self.requests.append((method, path))
        if path == "/login":
            return httpx.Response(200, json={"access_token": "FAKE-JWT-SECRET"})
        if path.startswith("/uploads/"):
            identifier = int(path.rsplit("/", 1)[1].split(".")[0])
            return httpx.Response(200, content=self.images[identifier])
        if request.headers.get("Authorization") != "Bearer FAKE-JWT-SECRET":
            return httpx.Response(401, json={"error": "unauthorized"})
        payload = json.loads(request.content) if request.content else {}
        if path == "/api/devices" and method == "GET":
            value = [self.device]
        elif path == "/api/devices/42":
            if method == "PATCH":
                assert set(payload["device"]) == {"playlist_id"}  # No firmware/rate/MAC writes.
                self.device.update(payload["device"])
            value = self.device
        elif path == "/api/screens" and method == "GET":
            value = list(self.screens.values())
        elif path == "/api/screens" or path.startswith("/api/screens/"):
            identifier = len(self.screens)+1 if method == "POST" else int(path.rsplit("/", 1)[1])
            screen = self.screens.setdefault(identifier, {"id": identifier})
            incoming = payload["screen"]
            assert incoming["preprocessed"] is True
            frame = self.frames[incoming["uri"]]
            screen.update({key: value for key, value in incoming.items() if key != "uri"})
            screen["uri"] = f"/uploads/{identifier}.png"
            self.images[identifier] = png(300) if self.corrupt else frame
            if method == "POST" and self.timeout_create:
                self.timeout_create = False
                raise httpx.ReadTimeout("simulated ambiguous accepted creation")
            value = screen
        elif path == "/api/playlists" and method == "GET":
            value = list(self.playlists.values())
        elif path == "/api/playlists" and method == "POST":
            identifier = max(self.playlists)+1
            playlist = deepcopy(payload["playlist"])
            playlist["id"] = identifier
            playlist["items"] = [{"id": 100+index, "screen_id": item["screen_id"]}
                                 for index, item in enumerate(playlist["items"])]
            playlist["current_item_id"] = playlist["items"][0]["id"]
            self.playlists[identifier] = playlist
            value = playlist
        elif path.startswith("/api/playlists/"):
            playlist = self.playlists[int(path.rsplit("/", 1)[1])]
            if method == "PATCH":
                assert "items" not in payload["playlist"]  # Existing items/IDs stay stable.
                playlist.update(payload["playlist"])
            value = playlist
        else:
            return httpx.Response(404)
        return httpx.Response(200, json={"data": value})

    def frame(self, data):
        uri = "http://127.0.0.1:8765/frames/"+digest(data)+".png"
        self.frames[uri] = data
        return uri


@pytest.fixture
def api(tmp_path):
    credentials = tmp_path / "credentials.json"
    credentials.write_text(json.dumps({"login": "fake@example.invalid", "password": "FAKE-PASS"}))
    server = FakeTerminus()
    with httpx.Client(transport=httpx.MockTransport(server.handler)) as client:
        yield TerminusClient(ORIGIN, credentials, client=client), server


def test_double_buffer_verified_before_switch_and_resources_bounded(api):
    client, server = api
    resources, snapshots = {}, []
    def persist():
        snapshots.append(deepcopy(resources))
    for index in range(4):
        data = png(index)
        result = client.handoff(data, server.frame(data), resources, persist, device_id=42)
        assert result == "accepted"
        playlist = server.playlists[resources["playlist_id"]]
        current = next(item for item in playlist["items"]
                       if item["id"] == playlist["current_item_id"])
        assert server.images[current["screen_id"]] == data
        assert len(server.screens) == 2 and len(server.playlists) == 2
    assert resources["previous_playlist_id"] == 9
    assert snapshots[0].get("owner") and "playlist_id" not in snapshots[0]
    assert not any(method == "DELETE" for method, _ in server.requests)
    assert not any(path in {"/api/display", "/api/setup"} for _, path in server.requests)
    assert all(secret not in json.dumps(snapshots) for secret in
               ("FAKE-JWT-SECRET", "FAKE-DEVICE-SECRET", "FAKE-PASS"))


def test_corrupt_inactive_frame_cannot_replace_last_good(api):
    client, server = api
    resources = {}
    first = png()
    client.handoff(first, server.frame(first), resources, lambda: None)
    playlist = deepcopy(server.playlists[resources["playlist_id"]])
    server.corrupt = True
    second = png(2)
    with pytest.raises(TerminusError, match="pixels"):
        client.handoff(second, server.frame(second), resources, lambda: None)
    assert server.playlists[playlist["id"]] == playlist
    assert server.images[playlist["items"][0]["screen_id"]] == first


def test_ambiguous_create_recovered_by_persisted_name_without_duplicate(api):
    client, server = api
    resources = {}
    data = png()
    server.timeout_create = True
    with pytest.raises(TerminusError, match="no automatic"):
        client.handoff(data, server.frame(data), resources, lambda: None)
    owner = resources["owner"]
    client.handoff(data, server.frame(data), resources, lambda: None)
    assert resources["owner"] == owner and len(server.screens) == 2


def test_external_playlist_change_is_respected_and_restore_is_idempotent(api):
    client, server = api
    resources = {}
    data = png()
    client.handoff(data, server.frame(data), resources, lambda: None)
    server.device["playlist_id"] = 77
    before = len(server.requests)
    with pytest.raises(TerminusError, match="externally"):
        client.handoff(data, server.frame(data), resources, lambda: None)
    assert all(method == "GET" for method, _ in server.requests[before:])
    server.device["playlist_id"] = resources["playlist_id"]
    client.restore(resources)
    client.restore(resources)
    assert server.device["playlist_id"] == 9 and resources["restored"]
    with pytest.raises(TerminusError, match="restored"):
        client.handoff(data, server.frame(data), resources, lambda: None)


def test_new_state_cannot_take_over_an_already_managed_device(api):
    client, server = api
    data = png()
    client.handoff(data, server.frame(data), {}, lambda: None)
    with pytest.raises(TerminusError, match="original state"):
        client.handoff(data, server.frame(data), {}, lambda: None)


def test_long_running_worker_renews_login_before_default_token_expiry(api, monkeypatch):
    client, server = api
    clock = [0]
    monkeypatch.setattr("backyard_birds.terminus.time.monotonic", lambda: clock[0])
    client.device(42)
    clock[0] = 899
    client.device(42)
    assert server.requests.count(("POST", "/login")) == 1
    clock[0] = 900
    client.device(42)
    assert server.requests.count(("POST", "/login")) == 2


@pytest.mark.parametrize("origin", ["https://example.com", "http://8.8.8.8", "http://192.168.1.1/x",
                                   "http://user:pass@192.168.1.1", "http://192.168.1.1?token=x"])
def test_public_credentials_query_or_path_are_not_valid_origins(origin):
    with pytest.raises(TerminusError):
        local_origin(origin)


def test_redirects_and_authentication_failures_are_sanitized(tmp_path):
    credentials = tmp_path / "credentials.json"
    credentials.write_text(json.dumps({"access_token": "FAKE-SECRET"}))
    for status in (302, 401):
        def handler(request, status=status):
            return httpx.Response(status, headers={"Location": "https://example.com/FAKE-SECRET"},
                                  json={"error": "FAKE-SECRET"})

        with httpx.Client(transport=httpx.MockTransport(handler)) as transport:
            client = TerminusClient(ORIGIN, credentials, client=transport)
            with pytest.raises(TerminusError) as error:
                client.device(42)
            assert "FAKE-SECRET" not in str(error.value)
