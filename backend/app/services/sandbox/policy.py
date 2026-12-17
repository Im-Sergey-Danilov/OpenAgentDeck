"""
Decides whether a user may use the sandbox and with which limits, based on live admin settings.
"""
from dataclasses import dataclass

from app.models import Role, User
from app.services.settings_service import settings_service


@dataclass
class SandboxLimits:
    timeout: int
    network: bool
    memory_mb: int


class SandboxPolicy:
    def allowed(self, user: User) -> bool:
        cfg = settings_service.section("sandbox")
        try:
            minimum = Role(cfg["min_role"])
        except ValueError:
            minimum = Role.ADMIN
        return bool(cfg["enabled"]) and user.has_role(minimum)

    def terminal_allowed(self, user: User) -> bool:
        cfg = settings_service.section("sandbox")
        return self.allowed(user) and (bool(cfg["terminal_for_users"]) or user.has_role(Role.ADMIN))

    def limits(self) -> SandboxLimits:
        cfg = settings_service.section("sandbox")
        return SandboxLimits(int(cfg["timeout_seconds"]), bool(cfg["network"]), int(cfg["memory_mb"]))


sandbox_policy = SandboxPolicy()
