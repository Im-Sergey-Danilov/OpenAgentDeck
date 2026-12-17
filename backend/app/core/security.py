"""
Password hashing, JWT session tokens and API key generation/hashing.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import VerifyMismatchError, InvalidHashError

from app.core.config import get_config


class PasswordHasher:
    def __init__(self) -> None:
        self._argon = _Argon2()

    def hash(self, password: str) -> str:
        return self._argon.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._argon.verify(password_hash, password)
        except (VerifyMismatchError, InvalidHashError):
            return False


class TokenService:
    algorithm = "HS256"

    def __init__(self, secret: str, ttl_minutes: int):
        self._secret = secret
        self._ttl = timedelta(minutes=ttl_minutes)

    def issue(self, user_id: str) -> str:
        now = datetime.now(timezone.utc)
        payload = {"sub": user_id, "iat": now, "exp": now + self._ttl}
        return jwt.encode(payload, self._secret, algorithm=self.algorithm)

    def decode(self, token: str) -> str | None:
        try:
            return jwt.decode(token, self._secret, algorithms=[self.algorithm])["sub"]
        except jwt.PyJWTError:
            return None


class ApiKeyCodec:
    prefix = "sk-aui-"

    def generate(self) -> str:
        return self.prefix + secrets.token_urlsafe(32)

    @staticmethod
    def digest(key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()


password_hasher = PasswordHasher()
token_service = TokenService(get_config().jwt_secret, get_config().jwt_ttl_minutes)
api_key_codec = ApiKeyCodec()
