"""
Single sign-on endpoints: redirect to the identity provider and handle its callback.
"""
import logging
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session
from app.services.auth.oidc_service import oidc_service
from app.services.auth_service import AuthService
from app.services.errors import ServiceError

router = APIRouter(prefix="/api/auth/oidc", tags=["auth"])
log = logging.getLogger(__name__)


def _redirect_uri(request: Request) -> str:
    return str(request.base_url).rstrip("/") + "/api/auth/oidc/callback"


@router.get("/login")
async def login(request: Request):
    try:
        return RedirectResponse(await oidc_service.authorization_url(_redirect_uri(request)))
    except Exception as exc:
        log.warning("oidc login failed: %s", exc)
        return RedirectResponse(f"/login#error={quote(str(exc)[:200])}")


@router.get("/callback")
async def callback(request: Request, code: str = "", state: str = "", error: str = "",
                   session: AsyncSession = Session):
    if error or not code:
        return RedirectResponse(f"/login#error={quote(error or 'Login cancelled')}")
    try:
        user = await oidc_service.login(session, code, state, _redirect_uri(request))
    except ServiceError as exc:
        return RedirectResponse(f"/login#error={quote(exc.detail)}")
    except Exception as exc:
        log.exception("oidc callback failed")
        return RedirectResponse(f"/login#error={quote(str(exc)[:200])}")
    return RedirectResponse(f"/login#token={AuthService.issue_token(user)}")
