"""
Branding images: admin upload and public, cache-friendly delivery.
"""
from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from app.api.deps import admin_user
from app.models import User
from app.services.branding_assets import branding_assets

router = APIRouter(prefix="/api", tags=["branding"])


@router.post("/admin/branding/assets")
async def upload(file: UploadFile = File(...), _: User = Depends(admin_user)):
    return {"url": branding_assets.save(file.filename or "", await file.read())}


@router.get("/branding/assets/{name}")
async def asset(name: str):
    data, mime = branding_assets.load(name)
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "X-Content-Type-Options": "nosniff",
               "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox"}
    return Response(data, media_type=mime, headers=headers)
