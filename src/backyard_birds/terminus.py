"""Authenticated local Terminus API adapter with verified, double-buffered OG handoff."""

import ipaddress
import json
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

import httpx

from backyard_birds.illustrations import digest
from backyard_birds.og_refresh import pixel_digest


class TerminusError(ValueError):
    """Sanitized error: never include credentials, response bodies or device API keys."""


class TerminusAuthError(TerminusError):
    """Stop unattended delivery rather than repeatedly trying rejected credentials."""


def local_origin(value: str) -> str:
    parsed = urlsplit(value)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
        local = address.is_loopback or any(address in ipaddress.ip_network(network) for network in
            ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16") if address.version == 4)
        port = parsed.port
    except ValueError:
        raise TerminusError("Use an explicit private/loopback IP origin") from None
    if (not local or parsed.scheme not in {"http", "https"} or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
            or port == 0):
        raise TerminusError("Terminus and frame origins must stay on the private LAN")
    return value.rstrip("/")


class TerminusClient:
    def __init__(self, origin: str, credentials: Path, *, client: httpx.Client | None = None):
        self.origin = local_origin(origin)
        self.credentials = json.loads(credentials.read_text("utf-8-sig"))
        self.credentials["login"] = (self.credentials.get("login") or
                                     self.credentials.get("username") or
                                     self.credentials.get("email"))
        self.token = self.credentials.get("access_token", "")
        self.login_at = None
        self.owned_client = client is None
        self.client = client or httpx.Client(timeout=30, follow_redirects=False, trust_env=False)

    def close(self) -> None:
        if self.owned_client:
            self.client.close()

    def login(self) -> None:
        if not all(self.credentials.get(key) for key in ("login", "password")):
            raise TerminusAuthError("Terminus needs login/password or a valid access_token")
        response = self._send("POST", "/login", json={key: self.credentials[key]
                                                     for key in ("login", "password")})
        try:
            token = response.json().get("access_token") or response.headers.get("Authorization")
            if not isinstance(token, str) or not token.strip():
                raise ValueError
            self.token = token.removeprefix("Bearer ").strip()
            self.login_at = time.monotonic()
        except (ValueError, TypeError, AttributeError):
            raise TerminusAuthError("Terminus login did not return an API token") from None

    def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            response = self.client.request(method, self.origin+path,
                                           follow_redirects=False, **kwargs)
        except httpx.HTTPError:
            raise TerminusError("Terminus request failed; no automatic mutation retry") from None
        if response.status_code not in {200, 201, 401}:
            raise TerminusError(f"Terminus refused {method} {path} ({response.status_code})")
        if len(response.content) > 2_000_000:
            raise TerminusError("Terminus response exceeded its bounded size")
        return response

    def request(self, method: str, path: str, payload: dict | None = None):
        # Renew before Terminus' default 30-minute access-token lifetime. Its auth
        # middleware can reject expired sessions with 400 rather than 401.
        if not self.token or (self.login_at is not None
                              and time.monotonic()-self.login_at >= 900):
            self.login()
        headers = {"Authorization": "Bearer "+self.token, "Accept": "application/json"}
        response = self._send(method, path, headers=headers,
                              **({"json": payload} if payload is not None else {}))
        if response.status_code == 401 and self.credentials.get("login"):
            self.login()  # Authentication rejection is safe to retry once; timeouts are not.
            headers["Authorization"] = "Bearer "+self.token
            response = self._send(method, path, headers=headers,
                                  **({"json": payload} if payload is not None else {}))
        if response.status_code == 401:
            raise TerminusAuthError("Terminus API authentication was rejected")
        try:
            return response.json()["data"]
        except (ValueError, KeyError, TypeError):
            raise TerminusError("Terminus API response did not match its contract") from None

    def device(self, identifier: int | None) -> dict:
        if identifier is None:
            devices = self.request("GET", "/api/devices")
            matches = [device for device in devices if
                       (device.get("width"), device.get("height")) == (800, 480)]
            if len(matches) != 1:
                raise TerminusError("Configure device_id: cannot uniquely identify the OG")
            device = matches[0]
        else:
            if type(identifier) is not int or identifier <= 0:
                raise TerminusError("device_id must be a positive integer")
            device = self.request("GET", f"/api/devices/{identifier}")
        if ((device.get("width"), device.get("height")) != (800, 480)
                or type(device.get("id")) is not int or type(device.get("model_id")) is not int
                or type(device.get("refresh_rate")) is not int
                or not 1 <= device["refresh_rate"] <= 86400):
            raise TerminusError("Target must report the OG 800x480 model and refresh interval")
        return device

    def verify_image(self, screen: dict, data: bytes) -> None:
        uri = urljoin(self.origin+"/", screen["uri"])
        parts = urlsplit(uri)
        origin = f"{parts.scheme}://{parts.netloc}"
        if (origin != self.origin or not parts.path.startswith("/uploads/") or parts.query
                or parts.fragment or ".." in parts.path or "%" in parts.path):
            raise TerminusError("Terminus must cache the frame on the configured local origin")
        response = self._send("GET", parts.path)
        if response.status_code != 200 or pixel_digest(response.content) != pixel_digest(data):
            raise TerminusError("Terminus changed native pixels; active frame retained")

    def handoff(self, data: bytes, frame_uri: str, resources: dict, persist, *,
                device_id: int | None = None) -> str:
        """Only switch the app-owned manual playlist after the inactive slot verifies.

        Resource names are persisted before POST; list/name recovery avoids duplicate creates
        after an ambiguous timeout. Two stable items allow a single atomic current-item switch.
        """
        pixel_digest(data)
        if resources.get("restored"):
            raise TerminusError("Delivery was restored/disabled; explicitly reconnect before use")
        uri = urlsplit(frame_uri)
        local_origin(f"{uri.scheme}://{uri.netloc}")
        if uri.query or uri.fragment or uri.path != f"/frames/{digest(data)}.png":
            raise TerminusError("Only the validated content-addressed PNG may be handed off")
        device = self.device(resources.get("device_id", device_id))
        if not resources:
            if device["playlist_id"] is not None:
                previous = self.request("GET", f"/api/playlists/{device['playlist_id']}")
                if previous["name"].startswith("backyard-birds-"):
                    raise TerminusError("Device is already app-managed; reuse its original state")
            resources.update(owner=uuid4().hex, server=self.origin, device_id=device["id"],
                             model_id=device["model_id"],
                             previous_playlist_id=device["playlist_id"])
            persist()
        if (resources["server"] != self.origin or resources["device_id"] != device["id"]
                or resources["model_id"] != device["model_id"]):
            raise TerminusError("Delivery state belongs to another server/device/model")
        name = "backyard-birds-"+resources["owner"]
        screens = self.request("GET", "/api/screens")
        slots = []
        for index in range(2):
            matches = [s for s in screens if s["name"] == f"{name}-{index}"]
            if len(matches) > 1 or (matches and matches[0]["model_id"] != device["model_id"]):
                raise TerminusError("Owned screen identity is ambiguous or changed")
            slots.append(matches[0] if matches else None)
        playlists = [p for p in self.request("GET", "/api/playlists") if p["name"] == name]
        if len(playlists) > 1:
            raise TerminusError("Owned playlist identity is ambiguous")
        playlist = (self.request("GET", f"/api/playlists/{playlists[0]['id']}")
                    if playlists else None)
        own_id = playlist["id"] if playlist else None
        if device["playlist_id"] not in {resources["previous_playlist_id"], own_id}:
            raise TerminusError("Device playlist changed externally; refusing to take it over")
        if resources.get("bound") and device["playlist_id"] != own_id:
            raise TerminusError("Device was detached from this app; delivery stopped")
        active = None
        if playlist:
            expected = {slot["id"] for slot in slots if slot}
            items = playlist.get("items", [])
            if playlist["mode"] != "manual" or len(items) != 2 or (
                    {item["screen_id"] for item in items} != expected):
                raise TerminusError("App playlist changed externally; active frame retained")
            current = next((item for item in items if item["id"] == playlist["current_item_id"]),
                           None)
            if current is None:
                raise TerminusError("App playlist has no valid current item")
            active = next(i for i, slot in enumerate(slots) if slot["id"] == current["screen_id"])
        target = 1-active if active is not None else 0
        for index in range(2):
            if index != target and slots[index] is not None:
                continue
            payload = {"uri": frame_uri, "preprocessed": True}
            if slots[index] is None:
                payload.update(name=f"{name}-{index}", label="Our Backyard Birds",
                               model_id=device["model_id"])
                slots[index] = self.request("POST", "/api/screens", {"screen": payload})
            else:
                slots[index] = self.request("PATCH", f"/api/screens/{slots[index]['id']}",
                                             {"screen": payload})
            self.verify_image(slots[index], data)
        if playlist is None:
            playlist = self.request("POST", "/api/playlists", {"playlist": {
                "name": name, "label": "Our Backyard Birds", "mode": "manual",
                "items": [{"screen_id": slot["id"]} for slot in slots]}})
        item = next(item for item in playlist["items"] if item["screen_id"] == slots[target]["id"])
        if playlist["current_item_id"] != item["id"]:
            playlist = self.request("PATCH", f"/api/playlists/{playlist['id']}", {"playlist": {
                "name": name, "label": "Our Backyard Birds", "mode": "manual",
                "current_item_id": item["id"]}})
        if playlist["current_item_id"] != item["id"]:
            raise TerminusError("Terminus did not confirm the selected frame")
        resources.update(playlist_id=playlist["id"], screen_ids=[slot["id"] for slot in slots])
        persist()
        if device["playlist_id"] != playlist["id"]:
            self.request("PATCH", f"/api/devices/{device['id']}",
                         {"device": {"playlist_id": playlist["id"]}})
        if self.device(device["id"])["playlist_id"] != playlist["id"]:
            raise TerminusError("Terminus did not confirm the device binding")
        resources["bound"] = True
        persist()
        return "accepted"  # Server acceptance is not a physical display acknowledgement.

    def restore(self, resources: dict) -> None:
        device = self.device(resources["device_id"])
        if resources["server"] != self.origin:
            raise TerminusError("State belongs to another server")
        if device["playlist_id"] == resources["previous_playlist_id"]:
            if ("previous_refresh_rate" in resources
                    and device["refresh_rate"] == resources.get("managed_refresh_rate")
                    and device["refresh_rate"] != resources["previous_refresh_rate"]):
                self.request("PATCH", f"/api/devices/{device['id']}",
                             {"device": {"refresh_rate": resources["previous_refresh_rate"]}})
                if self.device(device["id"])["refresh_rate"] != resources["previous_refresh_rate"]:
                    raise TerminusError("Terminus did not confirm interval restoration")
            resources.update(restored=True, bound=False)
            return
        if device["playlist_id"] != resources["playlist_id"]:
            raise TerminusError("Device ownership changed; refusing automatic restore")
        changes = {"playlist_id": resources["previous_playlist_id"]}
        if ("previous_refresh_rate" in resources
                and device["refresh_rate"] == resources.get("managed_refresh_rate")):
            changes["refresh_rate"] = resources["previous_refresh_rate"]
        self.request("PATCH", f"/api/devices/{device['id']}", {"device": changes})
        restored = self.device(device["id"])
        if restored["playlist_id"] != resources["previous_playlist_id"]:
            raise TerminusError("Terminus did not confirm restoration")
        if "refresh_rate" in changes and restored["refresh_rate"] != changes["refresh_rate"]:
            raise TerminusError("Terminus did not confirm interval restoration")
        resources.update(restored=True, bound=False)
