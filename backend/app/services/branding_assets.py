"""
Stores images uploaded for branding (logos, favicon, avatars, login background) and serves them safely.
"""
import re
import uuid
from pathlib import Path

from app.core.config import get_config
from app.services.errors import BadRequest, NotFound

ALLOWED = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif",
           "svg": "image/svg+xml", "ico": "image/x-icon"}
NAME = re.compile(r"^[0-9a-f]{32}\.[a-z]{3,4}$")


class BrandingAssets:
    max_bytes = 5 * 1024 * 1024
    root = Path(get_config().data_dir).resolve() / "branding"

    def save(self, filename: str, data: bytes) -> str:
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED:
            raise BadRequest("Use a PNG, JPG, WebP, GIF, SVG or ICO image")
        if len(data) > self.max_bytes:
            raise BadRequest("Images must be smaller than 5 MB")
        self.root.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex}.{ext}"
        (self.root / name).write_bytes(data)
        return f"/api/branding/assets/{name}"

    def load(self, name: str) -> tuple[bytes, str]:
        path = self.root / name
        if not NAME.match(name) or not path.is_file():
            raise NotFound("Asset not found")
        return path.read_bytes(), ALLOWED[name.rsplit(".", 1)[1]]


branding_assets = BrandingAssets()
