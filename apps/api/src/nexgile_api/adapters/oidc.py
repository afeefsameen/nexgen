"""OIDC adapter interface and development-only mock stub."""

from dataclasses import dataclass
from typing import Protocol

from nexgile_api.core.config import get_settings
from nexgile_api.core.errors import PermissionDeniedError


@dataclass(frozen=True)
class OIDCIdentity:
    """Verified identity claims extracted strictly from an OIDC token."""

    issuer: str
    subject: str
    email: str
    mfa_verified: bool


class OIDCAdapter(Protocol):
    """Protocol for OIDC authentication providers."""

    def verify_code(self, code: str) -> OIDCIdentity:
        """Exchange/verify an authorization code or token and return verified claims."""
        ...


class MockOIDCAdapter:
    """Development-only OIDC stub; rejects mock: tokens outside development."""

    def verify_code(self, code: str) -> OIDCIdentity:
        settings = get_settings()
        if code.startswith("mock:") and (
            settings.app_env != "development" or settings.oidc_mode != "mock"
        ):
            raise PermissionDeniedError("Mock OIDC tokens are disabled outside development")

        if not code.startswith("mock:"):
            raise PermissionDeniedError("External OIDC provider not configured for this build")

        parts = code.split(":")
        email = parts[1] if len(parts) > 1 and parts[1] else "client@alpha.test"
        mfa_verified = len(parts) > 2 and parts[2] == "mfa"
        return OIDCIdentity(
            issuer="https://mock-oidc.nexgile.local",
            subject=f"mock-sub:{email}",
            email=email,
            mfa_verified=mfa_verified,
        )
