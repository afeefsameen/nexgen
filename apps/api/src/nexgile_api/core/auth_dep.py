"""FastAPI authentication, CSRF, and scoped ExecutionContext dependency."""

import hashlib
import secrets
from collections.abc import AsyncIterator
from uuid import uuid4

from fastapi import Depends, HTTPException, Request

from nexgile_api.core.context import ExecutionContext, context_scope
from nexgile_api.core.db import NexgileAsyncSession, get_db_session
from nexgile_api.core.repository import ScopedRepository

SESSION_COOKIE_NAME = "nexgile_session"
CSRF_COOKIE_NAME = "nexgile_csrf"
CSRF_HEADER_NAME = "x-csrf-token"


def hash_session_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a session token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_token_pair() -> tuple[str, str]:
    """Generate a fresh random session token and CSRF token."""
    return secrets.token_urlsafe(32), secrets.token_urlsafe(24)


async def get_scoped_repo(
    session: NexgileAsyncSession = Depends(get_db_session),  # noqa: B008
) -> ScopedRepository:
    """Yield a ScopedRepository wrapping NexgileAsyncSession."""
    return ScopedRepository(session)


async def get_authenticated_context(
    request: Request,
    repo: ScopedRepository = Depends(get_scoped_repo),  # noqa: B008
) -> AsyncIterator[tuple[ExecutionContext, ScopedRepository]]:
    """Authenticate session cookie, verify CSRF on mutations, and bind ExecutionContext."""
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        csrf_header = request.headers.get(CSRF_HEADER_NAME)
        if not csrf_cookie or not csrf_header or not secrets.compare_digest(
            csrf_cookie, csrf_header
        ):
            raise HTTPException(status_code=403, detail="CSRF verification failed")

    token_hash = hash_session_token(raw_token)
    sess = await repo.lookup_session_by_token(token_hash=token_hash)
    if sess is None:
        raise HTTPException(status_code=401, detail="Session expired or invalid")

    scopes = await repo.resolve_user_scopes(
        firm_id=sess.firm_id,
        user_id=sess.user_id,
        roles=sess.roles,
    )
    with context_scope(
        firm_id=sess.firm_id,
        user_id=sess.user_id,
        roles=sess.roles,
        active_user_group=sess.active_user_group,
        authorized_household_ids=scopes.authorized_household_ids,
        authorized_plan_ids=scopes.authorized_plan_ids,
        authorized_participant_ids=scopes.authorized_participant_ids,
        is_firm_wide_compliance=scopes.is_firm_wide_compliance,
        request_id=str(uuid4()),
    ) as ctx:
        yield ctx, repo
