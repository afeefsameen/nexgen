"""Pre-auth lookup service delegating to ScopedRepository."""

from nexgile_api.core.repository import LoginLookupResult, ScopedRepository, SessionLookupResult


async def lookup_user_for_login(
    repo: ScopedRepository,
    *,
    firm_slug: str,
    verified_email: str,
) -> LoginLookupResult | None:
    """Resolve user and firm_id from a verified OIDC email and requested firm_slug."""
    return await repo.lookup_user_for_login(
        firm_slug=firm_slug,
        verified_email=verified_email,
    )


async def lookup_session_by_token(
    repo: ScopedRepository,
    *,
    token_hash: str,
) -> SessionLookupResult | None:
    """Resolve firm_id, user_id, and active roles from an active session token_hash."""
    return await repo.lookup_session_by_token(token_hash=token_hash)
