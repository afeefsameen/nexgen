"""Phase 1 wealth dashboard tests: Decimal math, timeline, drill-down, idempotent sync."""

from collections.abc import AsyncIterator
from decimal import Decimal
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from nexgile_api.core import db as core_db
from nexgile_api.core.db import Base, create_engine_and_sessionmaker
from nexgile_api.core.triggers import apply_sqlite_triggers
from nexgile_api.main import app, rate_limiter
from nexgile_api.seeds.seed_dev import (
    CUSTODIAN_SCHWAB_ID,
    HH_ALPHA_1_ID,
    HH_ALPHA_2_ID,
    seed_dev,
)


@pytest.fixture
async def p1_client(tmp_path: Path) -> AsyncIterator[AsyncClient]:
    """Create isolated SQLite DB with Phase 0 + Phase 1 seed data."""
    rate_limiter.reset()
    db_file = tmp_path / "test_phase1.db"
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


async def test_net_worth_timeline_and_drilldown_math(p1_client: AsyncClient) -> None:
    """Verify hand-verified Decimal net worth, liabilities sign convention, and drill-down."""
    login = await p1_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    assert login.status_code == 200
    csrf = login.cookies.get("nexgile_csrf") or ""

    # 1. Net-worth timeline has 6 points; latest: 1,250,000 + 380,000 - 420,000 - 4,850 = 1,205,150
    tl_res = await p1_client.get("/api/v1/portfolios/net-worth-timeline")
    assert tl_res.status_code == 200
    points = tl_res.json()
    assert len(points) == 6
    latest = points[-1]
    assert Decimal(latest["assets_total"]) == Decimal("1630000.0000")
    assert Decimal(latest["liabilities_total"]) == Decimal("-424850.0000")
    assert Decimal(latest["net_worth"]) == Decimal("1205150.0000")

    # 2. Accounts list includes assets and negative-signed liabilities
    accts_res = await p1_client.get("/api/v1/accounts")
    assert accts_res.status_code == 200
    accts = accts_res.json()
    assert len(accts) == 4
    taxable = next(a for a in accts if a["account_type"] == "taxable")

    # 3. Drill down to holdings -> unrealized gain = 855,000 - 660,000 = 195,000
    hold_res = await p1_client.get(f"/api/v1/accounts/{taxable['id']}/holdings")
    assert hold_res.status_code == 200
    holdings = hold_res.json()
    vti = next(h for h in holdings if h["symbol"] == "VTI")
    assert Decimal(vti["unrealized_gain"]) == Decimal("195000.0000")

    # 4. Drill down to tax lots
    lots_res = await p1_client.get(f"/api/v1/accounts/holdings/{vti['id']}/tax-lots")
    assert lots_res.status_code == 200
    assert len(lots_res.json()) == 2

    # 5. Goals funding = 1,250,000 + 380,000 = 1,630,000
    goals_res = await p1_client.get("/api/v1/goals")
    assert goals_res.status_code == 200
    goals = goals_res.json()
    assert len(goals) == 1
    assert Decimal(goals[0]["funded_amount"]) == Decimal("1630000.0000")

    # 6. Scenario is never book of record
    scen_res = await p1_client.post(
        f"/api/v1/goals/{goals[0]['id']}/scenarios",
        json={
            "name": "Higher Savings",
            "assumptions": {"monthly_add": "2500", "return_pct": "6.5"},
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert scen_res.status_code == 201
    assert scen_res.json()["is_book_of_record"] is False


async def test_mock_custodian_sync_idempotency_and_cross_household_block(
    p1_client: AsyncClient,
) -> None:
    """Running mock sync twice skips duplicates; cross-household timeline is denied."""
    login = await p1_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:client@alpha.test:mfa"},
    )
    csrf = login.cookies.get("nexgile_csrf") or ""

    # First sync inserts 2 dividend transactions (for 2 asset accounts)
    sync1 = await p1_client.post(
        f"/api/v1/portfolios/mock-sync?household_id={HH_ALPHA_1_ID}&custodian_id={CUSTODIAN_SCHWAB_ID}",
        headers={"X-CSRF-Token": csrf},
    )
    assert sync1.status_code == 200
    assert sync1.json()["transactions_inserted"] == 2
    assert sync1.json()["duplicates_skipped"] == 0

    # Second sync skips both as duplicates
    sync2 = await p1_client.post(
        f"/api/v1/portfolios/mock-sync?household_id={HH_ALPHA_1_ID}&custodian_id={CUSTODIAN_SCHWAB_ID}",
        headers={"X-CSRF-Token": csrf},
    )
    assert sync2.status_code == 200
    assert sync2.json()["transactions_inserted"] == 0
    assert sync2.json()["duplicates_skipped"] == 2

    # Cross-household timeline denied
    cross = await p1_client.get(
        f"/api/v1/portfolios/net-worth-timeline?household_id={HH_ALPHA_2_ID}"
    )
    assert cross.status_code == 403


async def test_compliance_login_audit_succeeds(p1_client: AsyncClient) -> None:
    """Compliance officer login succeeds even without household/plan assignments."""
    res = await p1_client.post(
        "/api/v1/auth/login",
        json={"firm_slug": "alpha-wealth", "oidc_code": "mock:compliance@alpha.test:mfa"},
    )
    assert res.status_code == 200
    assert "compliance_officer" in res.json()["roles"]
