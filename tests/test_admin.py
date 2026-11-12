import io
import threading
from contextlib import contextmanager

import httpx
from PIL import Image

from backyard_birds.admin import EDITABLE, Admin
from backyard_birds.illustrations import digest, write_json
from backyard_birds.terminus_service import INTERVALS

PASSWORD = "test-password-only"


@contextmanager
def running_admin(tmp_path):
    config = {"enabled": True, **{key: limits[2] for key, limits in INTERVALS.items()}}
    admin = Admin(config, tmp_path / "renders", tmp_path / "state", PASSWORD)
    with admin.server("127.0.0.1", 0) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield admin, f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def test_admin_requires_auth_and_saves_only_valid_settings(tmp_path):
    with running_admin(tmp_path) as (admin, url), httpx.Client(base_url=url) as client:
        assert client.get("/").status_code == 401
        assert client.get("/preview/backyard.png").status_code == 401
        client.auth = ("admin", PASSWORD)
        page = client.get("/")
        assert page.status_code == 200
        assert all(name in page.text for name in ("E1003", "E1004", "Portal", "Deferred"))
        assert PASSWORD not in page.text
        form = dict.fromkeys(EDITABLE, "120") | {"paused": "1"}
        assert client.post("/settings", data=form).status_code == 403
        form["csrf"] = admin.token
        assert client.post("/settings", data=form | {"poll_seconds": "1"}).status_code == 400
        assert client.post("/settings", data=form | {"device_id": "2"}).status_code == 400
        assert admin.controls() == {}
        assert client.post("/settings", data=form).status_code == 303
        assert admin.controls() == dict.fromkeys(EDITABLE, 120) | {"paused": True}


def test_admin_preview_serves_only_valid_manifest_images(tmp_path):
    with running_admin(tmp_path) as (admin, url), httpx.Client(
        base_url=url, auth=("admin", PASSWORD)
    ) as client:
        buffer = io.BytesIO()
        Image.new("1", (800, 480), 1).save(buffer, "PNG")
        image = buffer.getvalue()
        manifest = {"playlist": ["activity_2"], "images": {"activity_2": digest(image)}}
        write_json(admin.renders / "status.json", manifest)
        (admin.renders / "activity_2.png").write_bytes(image)
        assert client.get("/preview/activity_2.png").content == image
        assert client.get("/preview/backyard.png").status_code == 404
        assert client.get("/preview/terminus-credentials.json").status_code == 404
        (admin.renders / "activity_2.png").write_bytes(b"partial render")
        assert client.get("/preview/activity_2.png").status_code == 404
