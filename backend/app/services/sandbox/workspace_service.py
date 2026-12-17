"""
File access to a user's sandbox workspace for the Workspace page: list, download, upload, folders, delete.
Every path is resolved inside the user's own workspace root.
"""
import shutil
from datetime import datetime, timezone
from pathlib import Path

from app.services.errors import BadRequest, NotFound
from app.services.sandbox.bubblewrap import sandbox
from app.services.settings_service import settings_service


class WorkspaceService:
    def __init__(self, user_id: str):
        self.root = sandbox.user_dirs(user_id)[0].resolve()

    def resolve(self, relative: str) -> Path:
        target = (self.root / (relative or "").lstrip("/")).resolve()
        if target != self.root and self.root not in target.parents:
            raise BadRequest("Path is outside the workspace")
        return target

    def relative(self, path: Path) -> str:
        return "/" + str(path.relative_to(self.root)) if path != self.root else "/"

    def list(self, relative: str) -> list[dict]:
        folder = self.resolve(relative)
        if not folder.is_dir():
            raise NotFound("Folder not found")
        entries = []
        for child in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if child.is_symlink():
                continue
            stat = child.stat()
            entries.append({"name": child.name, "path": self.relative(child), "is_dir": child.is_dir(),
                            "size": stat.st_size if child.is_file() else None,
                            "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)})
        return entries

    def read(self, relative: str) -> tuple[bytes, str]:
        path = self.resolve(relative)
        if not path.is_file() or path.is_symlink():
            raise NotFound("File not found")
        return path.read_bytes(), path.name

    def usage(self) -> int:
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file() and not p.is_symlink())

    def write(self, folder: str, filename: str, data: bytes) -> str:
        quota = int(settings_service.get("sandbox", "workspace_quota_mb")) * 1024 * 1024
        if self.usage() + len(data) > quota:
            raise BadRequest("Workspace quota exceeded")
        name = Path(filename).name
        if not name or name in (".", ".."):
            raise BadRequest("Invalid file name")
        target = self.resolve(f"{folder.rstrip('/')}/{name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return self.relative(target)

    def mkdir(self, relative: str) -> None:
        self.resolve(relative).mkdir(parents=True, exist_ok=True)

    def delete(self, relative: str) -> None:
        path = self.resolve(relative)
        if path == self.root:
            raise BadRequest("The workspace root cannot be deleted")
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        elif path.exists() or path.is_symlink():
            path.unlink()
        else:
            raise NotFound("Not found")
