"""Acceptance matrix tests: search isolation, document download auth, scenario immutability."""

from collections.abc import AsyncIterator
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from nexgile_api.core import db as core_db
from nexgile_api.core.db import Base, create_engine_and_sessionmaker
from nexgile_api.core.triggers import apply_sqlite_triggers
from nexgile_api.main import app, rate_limiter
from nexgile_api.seeds.seed_dev import HH_ALPHA_1_ID, seed_dev


@pytest.fixture
async def matrix_client(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    """Create isolated SQLite DB + storage root for acceptance tests."""
    rate_limiter.reset()
    db_file = tmp_path / "test_matrix.db"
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


async def test_search_and_document_isolation_across_firms(matrix_client: AsyncClient) -> None:
    """Beta client cannot see Alpha records via search or document download."""
    # Alpha client uploads a private document
    alpha_login = await matrix_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    assert alpha_login.status_code == 200
    csrf_alpha = alpha_login.cookies.get("nexgile_csrf") or ""

    up = await matrix_client.post(
        "/api/v1/documents",
        json={
            "title": "Alpha Confidential Trust",
            "filename": "trust.txt",
            "category": "estate",
            "content_text": "Confidential Alpha contents",
            "household_id": str(HH_ALPHA_1_ID),
        },
        headers={"X-CSRF-Token": csrf_alpha},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Beta client logs in -> search returns 0 Alpha items, direct document download returns 404
    beta_login = await matrix_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "beta-capital", "oidc_code": "mock:client@beta.test"},
    )
    assert beta_login.status_code == 200

    search_res = await matrix_client.get("/api/v1/search?q=Alpha")
    assert search_res.status_code == 200
    assert search_res.json() == []

    dl_res = await matrix_client.get(f"/api/v1/documents/{doc_id}/versions/1/download")
    assert dl_res.status_code == 404


async def test_scenario_never_mutates_actual_goals_or_accounts(
    matrix_client: AsyncClient,
) -> None:
    """Creating a scenario leaves book-of-record goals and account balances unchanged."""
    login = await matrix_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    csrf = login.cookies.get("nexgile_csrf") or ""

    goals_before = (await matrix_client.get("/api/v1/goals")).json()
    accts_before = (await matrix_client.get("/api/v1/accounts")).json()

    scen = await matrix_client.post(
        f"/api/v1/goals/{goals_before[0]['id']}/scenarios",
        json={"name": "Aggressive", "assumptions": {"return_pct": "9.0"}},
        headers={"X-CSRF-Token": csrf},
    )
    assert scen.status_code == 201
    assert scen.json()["is_book_of_record"] is False

    goals_after = (await matrix_client.get("/api/v1/goals")).json()
    accts_after = (await matrix_client.get("/api/v1/accounts")).json()
    assert goals_after == goals_before
    assert accts_after == accts_before


async def test_approval_and_audit_trail_traceability(matrix_client: AsyncClient) -> None:
    """Every approval request and decision writes an immutable audit event."""
    adv = await matrix_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:advisor@alpha.test:mfa"},
    )
    csrf_adv = adv.cookies.get("nexgile_csrf") or ""

    req = await matrix_client.post(
        "/api/v1/approvals",
        json={
            "workflow_type": "distribution",
            "target_type": "trust",
            "target_id": str(uuid4()),
            "household_id": str(HH_ALPHA_1_ID),
            "payload_snapshot": {"amount": "15000.0000"},
        },
        headers={"X-CSRF-Token": csrf_adv},
    )
    assert req.status_code == 201
    appr_id = req.json()["id"]

    cli = await matrix_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    csrf_cli = cli.cookies.get("nexgile_csrf") or ""
    dec = await matrix_client.post(
        f"/api/v1/approvals/{appr_id}/decisions",
        json={"decision": "approved", "reason": "Approved distribution"},
        headers={"X-CSRF-Token": csrf_cli},
    )
    assert dec.status_code == 200

    audit = await matrix_client.get("/api/v1/audit/events")
    assert audit.status_code == 200
    actions = [e["action"] for e in audit.json()]
    assert "approval.requested" in actions
    assert "approval.approved" in actions
    assert Decimal(req.json()["payload_snapshot"]["amount"]) == Decimal("15000.0000")
