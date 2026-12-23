"""Phase 0B API integration tests: auth, CSRF, workspace switch, isolation, approvals."""

from collections.abc import AsyncIterator
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from nexgile_api.core import db as core_db
from nexgile_api.core.db import Base, create_engine_and_sessionmaker
from nexgile_api.core.triggers import apply_sqlite_triggers
from nexgile_api.main import app, rate_limiter
from nexgile_api.seeds.seed_dev import (
    HH_ALPHA_2_ID,
    seed_dev,
)


@pytest.fixture
async def api_client(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    """Create an isolated SQLite DB, seed dev data, and yield an AsyncClient."""
    rate_limiter.reset()
    db_file = tmp_path / "test_phase0b.db"
    engine, factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_file}")

    old_engine = core_db._engine
    old_factory = core_db._session_factory
    core_db._engine = engine
    core_db._session_factory = factory

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await apply_sqlite_triggers(conn)

    await seed_dev()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    core_db._engine = old_engine
    core_db._session_factory = old_factory
    await engine.dispose()


async def test_login_workspace_switch_and_isolation(api_client: AsyncClient) -> None:
    """Verify OIDC login, CSRF, workspace switching, and cross-household/firm isolation."""
    # Unauthenticated request returns 401
    unauth = await api_client.get("/api/v1/households")
    assert unauth.status_code == 401

    # Login as Elena Vance (multi-role: individual + institutional)
    login_res = await api_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    assert login_res.status_code == 200
    me = login_res.json()
    assert me["email"] == "client@alpha.test"
    assert me["active_user_group"] == "individual"
    assert set(me["available_user_groups"]) == {"individual", "institutional"}
    assert me["mfa_verified"] is True

    csrf = login_res.cookies.get("nexgile_csrf") or ""
    assert csrf

    # Household list shows only Vance Family Household (not Other Alpha Household)
    hh_res = await api_client.get("/api/v1/households")
    assert hh_res.status_code == 200
    households = hh_res.json()
    assert len(households) == 1
    assert households[0]["name"] == "Vance Family Household"

    # Cross-household access returns 404
    cross_hh = await api_client.get(f"/api/v1/households/{HH_ALPHA_2_ID}")
    assert cross_hh.status_code == 404

    # State-changing request without CSRF fails with 403
    no_csrf = await api_client.post(
        "/api/v1/auth/switch-workspace",
        json={"user_group": "institutional"},
    )
    assert no_csrf.status_code == 403

    # With CSRF header succeeds
    switched = await api_client.post(
        "/api/v1/auth/switch-workspace",
        json={"user_group": "institutional"},
        headers={"X-CSRF-Token": csrf},
    )
    assert switched.status_code == 200
    assert switched.json()["active_user_group"] == "institutional"


async def test_approvals_self_approval_forbidden_via_api(api_client: AsyncClient) -> None:
    """Requester cannot approve their own request; another authorized user can."""
    login_adv = await api_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:advisor@alpha.test:mfa"},
    )
    assert login_adv.status_code == 200
    csrf_adv = login_adv.cookies.get("nexgile_csrf") or ""

    # Advisor creates an approval request
    created = await api_client.post(
        "/api/v1/approvals",
        json={
            "workflow_type": "trade",
            "target_type": "order",
            "target_id": str(uuid4()),
            "household_id": "30000000-0000-0000-0000-000000000001",
            "payload_snapshot": {"symbol": "VTI"},
        },
        headers={"X-CSRF-Token": csrf_adv},
    )
    assert created.status_code == 201
    appr_id = created.json()["id"]

    # Advisor tries to self-approve -> 403
    self_dec = await api_client.post(
        f"/api/v1/approvals/{appr_id}/decisions",
        json={"decision": "approved", "reason": "self"},
        headers={"X-CSRF-Token": csrf_adv},
    )
    assert self_dec.status_code == 403

    # Client (Elena) logs in and approves -> 200
    login_cli = await api_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    csrf_cli = login_cli.cookies.get("nexgile_csrf") or ""
    ok_dec = await api_client.post(
        f"/api/v1/approvals/{appr_id}/decisions",
        json={"decision": "approved", "reason": "Looks good"},
        headers={"X-CSRF-Token": csrf_cli},
    )
    assert ok_dec.status_code == 200
    assert ok_dec.json()["status"] == "approved"


async def test_mock_oidc_token_rejected_outside_development(
    api_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Server must reject any mock: token when app_env != 'development'."""
    from nexgile_api.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "app_env", "production")

    res = await api_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    assert res.status_code == 403
    assert "disabled outside development" in res.json()["detail"]
