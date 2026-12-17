"""
Admin: read and update live application settings by section.
"""
from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import admin_user
from app.services.settings_service import settings_service

router = APIRouter(prefix="/api/admin/settings", tags=["admin"], dependencies=[Depends(admin_user)])


@router.get("")
async def all_settings():
    return settings_service.all_masked()


@router.put("/{section}")
async def update_section(section: str, values: dict):
    try:
        return await settings_service.update(section, values)
    except KeyError:
        raise HTTPException(404, "Unknown settings section")


@router.delete("/{section}")
async def reset_section(section: str):
    try:
        return await settings_service.reset(section)
    except KeyError:
        raise HTTPException(404, "Unknown settings section")
