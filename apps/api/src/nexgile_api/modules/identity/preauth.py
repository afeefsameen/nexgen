"""Narrow pre-auth lookup functions for Phase 0B login and session verification.

These are the ONLY two functions permitted to use _preauth_lookup_scope(), and they
return only the minimal fields required to establish ExecutionContext.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select

from nexgile_api.core.context import _preauth_lookup_scope
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.identity.models import AuthSession, Firm, User, UserRole


@dataclass(frozen=True)
class LoginLookupResult:
    """Minimal fields returned by pre-auth login lookup."""

    firm_id: UUID
    user_id: UUID
    is_active: bool
    mfa_enabled: bool
    roles: frozenset[str]


@dataclass(frozen=True)
class SessionLookupResult:
    """Minimal fields returned by pre-auth session lookup."""

    firm_id: UUID
    user_id: UUID
    active_user_group: str
    mfa_verified: bool
    roles: frozenset[str]


async def lookup_user_for_login(
    repo: ScopedRepository,
    *,
    firm_slug: str,
    verified_email: str,
) -> LoginLookupResult | None:
    """Resolve user and firm_id from a verified OIDC email and requested firm_slug."""
    with _preauth_lookup_scope():
        firm: Any = (
            await repo.execute(
                select(Firm.id, Firm.is_active).where(Firm.slug == firm_slug)
            )
        ).one_or_none()
        if firm is None or not firm[1]:
            return None
        firm_id: UUID = firm[0]

        user_row: Any = (
            await repo.execute(
                select(User.id, User.is_active, User.mfa_enabled).where(
                    User.firm_id == firm_id,
                    User.email == verified_email,
                )
            )
        ).one_or_none()
        if user_row is None:
            return None

        user_id, is_active, mfa_enabled = user_row
        role_rows = (
            await repo.execute(
                select(UserRole.role_name).where(
                    UserRole.firm_id == firm_id,
                    UserRole.user_id == user_id,
                    UserRole.is_active.is_(True),
                )
            )
        ).scalars().all()

        return LoginLookupResult(
            firm_id=firm_id,
            user_id=user_id,
            is_active=bool(is_active),
            mfa_enabled=bool(mfa_enabled),
            roles=frozenset(role_rows),
        )


async def lookup_session_by_token(
    repo: ScopedRepository,
    *,
    token_hash: str,
) -> SessionLookupResult | None:
    """Resolve firm_id, user_id, and active roles from an active session token_hash."""
    now = datetime.now(UTC)
    with _preauth_lookup_scope():
        sess_row: Any = (
            await repo.execute(
                select(
                    AuthSession.firm_id,
                    AuthSession.user_id,
                    AuthSession.active_user_group,
                    AuthSession.mfa_verified,
                    AuthSession.expires_at,
                    AuthSession.revoked_at,
                ).where(AuthSession.token_hash == token_hash)
            )
        ).one_or_none()
        if sess_row is None:
            return None

        firm_id, user_id, active_group, mfa_verified, expires_at, revoked_at = sess_row
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if revoked_at is not None or expires_at <= now:
            return None

        role_rows = (
            await repo.execute(
                select(UserRole.role_name).where(
                    UserRole.firm_id == firm_id,
                    UserRole.user_id == user_id,
                    UserRole.is_active.is_(True),
                )
            )
        ).scalars().all()

        return SessionLookupResult(
            firm_id=firm_id,
            user_id=user_id,
            active_user_group=active_group,
            mfa_verified=bool(mfa_verified),
            roles=frozenset(role_rows),
        )
