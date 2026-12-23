"""Identity and authentication API router."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from nexgile_api.adapters.oidc import MockOIDCAdapter
from nexgile_api.core.auth_dep import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    generate_token_pair,
    get_authenticated_context,
    get_scoped_repo,
    hash_session_token,
)
from nexgile_api.core.config import get_settings
from nexgile_api.core.context import ExecutionContext, context_scope
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.audit.service import record_audit_event
from nexgile_api.modules.identity.models import AuthSession, User
from nexgile_api.modules.identity.schemas import (
    LoginRequest,
    MFAVerifyRequest,
    SwitchWorkspaceRequest,
    UserMeResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
oidc_adapter = MockOIDCAdapter()


@router.post("/login", response_model=UserMeResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    repo: ScopedRepository = Depends(get_scoped_repo),  # noqa: B008
) -> UserMeResponse:
    """Authenticate via verified OIDC token (email/issuer/subject never from body)."""
    oidc_identity = oidc_adapter.verify_code(payload.oidc_code)
    lookup = await repo.lookup_user_for_login(
        firm_slug=payload.firm_slug.strip(),
        verified_email=oidc_identity.email,
    )
    if lookup is None:
        raise HTTPException(
            status_code=404,
            detail="Firm ID or user not found. Check your welcome email or ask your advisor.",
        )
    if not lookup.is_active:
        raise HTTPException(
            status_code=403,
            detail="This account is locked or deactivated. Contact your firm administrator.",
        )

    scopes = await repo.resolve_user_scopes(
        firm_id=lookup.firm_id,
        user_id=lookup.user_id,
        roles=lookup.roles,
    )
    raw_token, csrf_token = generate_token_pair()
    token_hash = hash_session_token(raw_token)
    settings = get_settings()
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.session_ttl_minutes)

    with context_scope(
        firm_id=lookup.firm_id,
        user_id=lookup.user_id,
        roles=lookup.roles,
        authorized_household_ids=scopes.authorized_household_ids,
        authorized_plan_ids=scopes.authorized_plan_ids,
        authorized_participant_ids=scopes.authorized_participant_ids,
        is_auth_service=True,
        request_id=str(uuid4()),
    ):
        user = await repo.get(User, lookup.user_id)
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")

        active_group = user.default_user_group
        if (
            scopes.available_user_groups
            and active_group not in scopes.available_user_groups
        ):
            active_group = sorted(scopes.available_user_groups)[0]

        auth_session = AuthSession(
            firm_id=lookup.firm_id,
            user_id=lookup.user_id,
            token_hash=token_hash,
            active_user_group=active_group,
            mfa_verified=oidc_identity.mfa_verified,
            expires_at=expires_at,
        )
        repo.add(auth_session)
        await repo.flush()
        await record_audit_event(
            repo,
            action="auth.login",
            target_type="user",
            target_id=lookup.user_id,
            household_id=next(iter(scopes.authorized_household_ids), None),
            plan_id=next(iter(scopes.authorized_plan_ids), None),
            after_state={
                "issuer": oidc_identity.issuer,
                "subject": oidc_identity.subject,
                "active_user_group": active_group,
            },
        )
        user_email = user.email
        user_name = user.full_name
        await repo.commit()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=False,  # Local HTTP dev; set True behind TLS in prod
        max_age=settings.session_ttl_minutes * 60,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=False,
        max_age=settings.session_ttl_minutes * 60,
    )

    return UserMeResponse(
        user_id=lookup.user_id,
        firm_id=lookup.firm_id,
        email=user_email,
        full_name=user_name,
        active_user_group=active_group,
        available_user_groups=sorted(scopes.available_user_groups),
        roles=sorted(lookup.roles),
        mfa_verified=oidc_identity.mfa_verified,
    )


@router.get("/me", response_model=UserMeResponse)
async def get_me(
    request: Request,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> UserMeResponse:
    """Return current authenticated user profile and active workspace."""
    ctx, repo = auth
    assert ctx.firm_id is not None and ctx.user_id is not None

    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    sess = await repo.lookup_session_by_token(token_hash=hash_session_token(raw_token))
    if sess is None:
        raise HTTPException(status_code=401, detail="Invalid session")

    scopes = await repo.resolve_user_scopes(
        firm_id=ctx.firm_id, user_id=ctx.user_id, roles=ctx.roles
    )
    user = await repo.get(User, ctx.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    return UserMeResponse(
        user_id=user.id,
        firm_id=user.firm_id,
        email=user.email,
        full_name=user.full_name,
        active_user_group=sess.active_user_group,
        available_user_groups=sorted(scopes.available_user_groups),
        roles=sorted(ctx.roles),
        mfa_verified=sess.mfa_verified,
    )


@router.post("/mfa/verify", response_model=UserMeResponse)
async def verify_mfa(
    payload: MFAVerifyRequest,
    request: Request,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> UserMeResponse:
    """Complete MFA step-up for the active session."""
    ctx, repo = auth
    if len(payload.code.strip()) < 6:
        raise HTTPException(status_code=400, detail="Invalid MFA verification code")

    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    sess_lookup = await repo.lookup_session_by_token(token_hash=hash_session_token(raw_token))
    if sess_lookup is None:
        raise HTTPException(status_code=401, detail="Invalid session")

    with context_scope(
        firm_id=ctx.firm_id,
        user_id=ctx.user_id,
        roles=ctx.roles,
        active_user_group=ctx.active_user_group,
        authorized_household_ids=ctx.authorized_household_ids,
        authorized_plan_ids=ctx.authorized_plan_ids,
        authorized_participant_ids=ctx.authorized_participant_ids,
        is_auth_service=True,
    ):
        sess_obj = await repo.get(AuthSession, sess_lookup.session_id)
        if sess_obj is not None:
            await repo.update(sess_obj, mfa_verified=True)
            await repo.commit()

    return await get_me(request, auth)


@router.post("/switch-workspace", response_model=UserMeResponse)
async def switch_workspace(
    payload: SwitchWorkspaceRequest,
    request: Request,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> UserMeResponse:
    """Switch active workspace for multi-role users."""
    ctx, repo = auth
    assert ctx.firm_id is not None and ctx.user_id is not None

    scopes = await repo.resolve_user_scopes(
        firm_id=ctx.firm_id, user_id=ctx.user_id, roles=ctx.roles
    )
    if payload.user_group not in scopes.available_user_groups:
        raise HTTPException(status_code=403, detail="User does not hold a role in that workspace")

    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    sess_lookup = await repo.lookup_session_by_token(token_hash=hash_session_token(raw_token))
    if sess_lookup is None:
        raise HTTPException(status_code=401, detail="Invalid session")

    with context_scope(
        firm_id=ctx.firm_id,
        user_id=ctx.user_id,
        roles=ctx.roles,
        active_user_group=payload.user_group,
        authorized_household_ids=ctx.authorized_household_ids,
        authorized_plan_ids=ctx.authorized_plan_ids,
        authorized_participant_ids=ctx.authorized_participant_ids,
        is_auth_service=True,
    ):
        sess_obj = await repo.get(AuthSession, sess_lookup.session_id)
        if sess_obj is not None:
            await repo.update(sess_obj, active_user_group=payload.user_group)
            await repo.commit()

    return await get_me(request, auth)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> dict[str, str]:
    """Revoke current session and clear cookies."""
    ctx, repo = auth
    raw_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    sess_lookup = await repo.lookup_session_by_token(token_hash=hash_session_token(raw_token))
    if sess_lookup is not None:
        with context_scope(
            firm_id=ctx.firm_id,
            user_id=ctx.user_id,
            roles=ctx.roles,
            is_auth_service=True,
        ):
            sess_obj = await repo.get(AuthSession, sess_lookup.session_id)
            if sess_obj is not None:
                await repo.update(sess_obj, revoked_at=datetime.now(UTC))
                await repo.commit()

    response.delete_cookie(SESSION_COOKIE_NAME)
    response.delete_cookie(CSRF_COOKIE_NAME)
    return {"status": "logged_out"}
