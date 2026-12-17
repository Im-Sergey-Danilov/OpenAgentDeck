"""
The user's sandbox: capability info, workspace file management and (when allowed) a direct terminal.
"""
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from app.api.deps import active_user
from app.models import User
from app.schemas.user_area import ExecIn
from app.services.sandbox.bubblewrap import sandbox
from app.services.sandbox.policy import sandbox_policy
from app.services.sandbox.workspace_service import WorkspaceService
from app.services.settings_service import settings_service

router = APIRouter(prefix="/api", tags=["sandbox"])


class FolderIn(BaseModel):
    path: str


def workspace_user(user: User = Depends(active_user)) -> User:
    if not sandbox_policy.allowed(user):
        raise HTTPException(403, "The workspace is not available for your account")
    return user


@router.get("/sandbox")
async def info(user: User = Depends(active_user)):
    allowed = sandbox_policy.allowed(user)
    return {"allowed": allowed, "installed": sandbox.available(), "terminal": sandbox_policy.terminal_allowed(user),
            "quota_mb": settings_service.get("sandbox", "workspace_quota_mb"),
            "used_bytes": WorkspaceService(user.id).usage() if allowed else 0}


@router.post("/sandbox/exec")
async def execute(body: ExecIn, user: User = Depends(active_user)):
    if not sandbox_policy.terminal_allowed(user):
        raise HTTPException(403, "The terminal is not available for your account")
    limits = sandbox_policy.limits()
    result = await sandbox.run(user.id, body.command, limits.timeout, limits.network, limits.memory_mb, body.cwd)
    return {"exit_code": result.exit_code, "output": result.output, "timed_out": result.timed_out, "cwd": result.cwd}


@router.get("/workspace")
async def list_files(path: str = "/", user: User = Depends(workspace_user)):
    return WorkspaceService(user.id).list(path)


@router.get("/workspace/file")
async def download(path: str, user: User = Depends(workspace_user)):
    data, name = WorkspaceService(user.id).read(path)
    return Response(data, media_type="application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@router.post("/workspace/upload")
async def upload(file: UploadFile = File(...), path: str = Form(default="/"), user: User = Depends(workspace_user)):
    return {"path": WorkspaceService(user.id).write(path, file.filename or "file", await file.read())}


@router.post("/workspace/folder")
async def folder(body: FolderIn, user: User = Depends(workspace_user)):
    WorkspaceService(user.id).mkdir(body.path)
    return {"ok": True}


@router.delete("/workspace")
async def delete(path: str, user: User = Depends(workspace_user)):
    WorkspaceService(user.id).delete(path)
    return {"ok": True}
