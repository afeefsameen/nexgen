"""OIDC adapter interface and Phase 0 mock stub."""

from dataclasses import dataclass
from typing import Protocol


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
    """Local development OIDC stub (Phase 0B wires full login flow)."""

    def verify_code(self, code: str) -> OIDCIdentity:
        # Format: "mock:<email>" or "mock:<email>:mfa"
        parts = code.split(":")
        email = parts[1] if len(parts) > 1 else "client@example.test"
        mfa_verified = len(parts) > 2 and parts[2] == "mfa"
        return OIDCIdentity(
            issuer="https://mock-oidc.nexgile.local",
            subject=f"mock-sub:{email}",
            email=email,
            mfa_verified=mfa_verified,
        )
