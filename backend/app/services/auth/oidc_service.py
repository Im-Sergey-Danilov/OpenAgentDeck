"""
OpenID Connect login (Keycloak and compatible): authorization redirect with PKCE, code exchange,
ID token validation, role mapping and account provisioning.
"""
import asyncio
import base64
import hashlib
import json
import secrets
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import redis_client
from app.models import Role, User
from app.services.errors import BadRequest, Forbidden
from app.services.settings_service import settings_service


class OidcService:
    def __init__(self) -> None:
        self._discovery: dict = {}
        self._issuer = ""

    @staticmethod
    def config() -> dict:
        cfg = settings_service.section("oidc")
        if not (cfg["enabled"] and cfg["issuer_url"] and cfg["client_id"]):
            raise BadRequest("Single sign-on is not configured")
        return cfg

    async def discovery(self) -> dict:
        issuer = self.config()["issuer_url"].rstrip("/")
        if self._issuer != issuer:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.get(f"{issuer}/.well-known/openid-configuration")
                response.raise_for_status()
            self._discovery, self._issuer = response.json(), issuer
        return self._discovery

    async def authorization_url(self, redirect_uri: str) -> str:
        cfg, meta = self.config(), await self.discovery()
        state, nonce, verifier = (secrets.token_urlsafe(24) for _ in range(3))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        await redis_client.set(f"aui:oidc:{state}", json.dumps({"nonce": nonce, "verifier": verifier}), ex=600)
        params = {
            "response_type": "code", "client_id": cfg["client_id"], "redirect_uri": redirect_uri,
            "scope": cfg["scopes"], "state": state, "nonce": nonce,
            "code_challenge": challenge, "code_challenge_method": "S256",
        }
        return f"{meta['authorization_endpoint']}?{urlencode(params)}"

    async def _claims(self, code: str, state: str, redirect_uri: str) -> dict:
        stored = await redis_client.getdel(f"aui:oidc:{state}")
        if not stored:
            raise BadRequest("Login session expired, try again")
        pending = json.loads(stored)
        cfg, meta = self.config(), await self.discovery()
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(meta["token_endpoint"], data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
                "client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
                "code_verifier": pending["verifier"],
            })
            if response.status_code >= 400:
                raise BadRequest(f"Token exchange failed: {response.text[:200]}")
            tokens = response.json()
            signing_key = await asyncio.to_thread(
                lambda: jwt.PyJWKClient(meta["jwks_uri"]).get_signing_key_from_jwt(tokens["id_token"]))
            claims = jwt.decode(tokens["id_token"], signing_key.key, algorithms=["RS256", "ES256", "PS256"],
                                audience=cfg["client_id"], issuer=meta["issuer"])
            if claims.get("nonce") != pending["nonce"]:
                raise BadRequest("Invalid login nonce")
            if meta.get("userinfo_endpoint"):
                info = await client.get(meta["userinfo_endpoint"],
                                        headers={"Authorization": f"Bearer {tokens['access_token']}"})
                if info.status_code < 400:
                    claims = {**info.json(), **claims}
            if tokens.get("access_token"):
                try:
                    access = jwt.decode(tokens["access_token"], options={"verify_signature": False})
                    claims = {**access, **claims}
                except jwt.PyJWTError:
                    pass
        return claims

    @staticmethod
    def _roles(claims: dict, path: str) -> set[str]:
        value = claims
        for part in path.split("."):
            value = value.get(part, {}) if isinstance(value, dict) else {}
        return set(value) if isinstance(value, list) else set()

    def map_role(self, claims: dict) -> Role | None:
        cfg = settings_service.section("oidc")
        roles = self._roles(claims, cfg["roles_claim"])
        for role, key in ((Role.ADMIN, "admin_roles"), (Role.POWER_USER, "power_user_roles"), (Role.USER, "user_roles")):
            wanted = {r.strip() for r in cfg[key].split(",") if r.strip()}
            if wanted & roles:
                return role
        return None

    async def login(self, session: AsyncSession, code: str, state: str, redirect_uri: str) -> User:
        claims = await self._claims(code, state, redirect_uri)
        subject, email = claims["sub"], (claims.get("email") or "").lower()
        if not email:
            raise BadRequest("The identity provider did not return an email address")
        user = await session.scalar(select(User).where(User.oidc_subject == subject)) or \
            await session.scalar(select(User).where(User.email == email))
        mapped = self.map_role(claims)
        cfg = settings_service.section("oidc")
        if user is None:
            if not cfg["auto_create"]:
                raise Forbidden("No account exists for this user")
            first = not await session.scalar(select(User.id).limit(1))
            default = Role(cfg["default_role"]) if cfg["default_role"] in Role.__members__.values() else Role.PENDING
            user = User(email=email, is_superadmin=first,
                        role=Role.ADMIN if first else (mapped or (Role.PENDING if default == Role.ADMIN else default)))
            session.add(user)
        user.oidc_subject = subject
        user.name = claims.get("name") or claims.get("preferred_username") or user.name or email
        if mapped and not user.is_superadmin:
            user.role = mapped
        await session.commit()
        return user


oidc_service = OidcService()
