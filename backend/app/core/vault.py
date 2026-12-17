"""
Secret vault: encrypts credentials with keys derived from the master key.
Each user gets an own derived key, so a leaked row of one user cannot be decrypted with another's scope.
"""
import base64
import json

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import get_config


class SecretVault:
    def __init__(self, master_key: str):
        self._master = master_key.encode()

    def _fernet(self, scope: str) -> Fernet:
        hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"aui-vault", info=scope.encode())
        return Fernet(base64.urlsafe_b64encode(hkdf.derive(self._master)))

    def encrypt(self, scope: str, data: dict) -> str:
        return self._fernet(scope).encrypt(json.dumps(data).encode()).decode()

    def decrypt(self, scope: str, token: str | None) -> dict:
        if not token:
            return {}
        try:
            return json.loads(self._fernet(scope).decrypt(token.encode()))
        except InvalidToken:
            return {}

    @staticmethod
    def user_scope(user_id: str) -> str:
        return f"user:{user_id}"

    system_scope = "system"


vault = SecretVault(get_config().vault_master_key)
