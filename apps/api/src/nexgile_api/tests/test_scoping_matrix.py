"""Comprehensive read/write scoping tests for all tenant-owned models and triggers."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from nexgile_api.core.context import context_scope
from nexgile_api.core.db import Base, NexgileAsyncSession, create_engine_and_sessionmaker
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.core.triggers import apply_sqlite_triggers
from nexgile_api.modules.advisor.models import AdvisorTeam, AdvisorTeamMembership
from nexgile_api.modules.approvals.models import Approval, ApprovalDecision
from nexgile_api.modules.audit.models import AuditEvent
from nexgile_api.modules.configs.models import EffectiveDatedConfig
from nexgile_api.modules.documents.models import DocumentObject, DocumentVersion
from nexgile_api.modules.households.models import (
    Household,
    HouseholdAdvisorAssignment,
    HouseholdMembership,
)
from nexgile_api.modules.identity.models import AuthSession, Firm, User, UserRole
from nexgile_api.modules.identity.preauth import lookup_session_by_token, lookup_user_for_login
from nexgile_api.modules.jobs.models import BackgroundJob
from nexgile_api.modules.plans.models import (
    Participant,
    Plan,
    PlanAdvisorAssignment,
    PlanSponsorRole,
)


@pytest.fixture
async def db_env(
    tmp_path: Path,
) -> AsyncIterator[tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]]]:
    db_file = tmp_path / "test_scoping.db"
    engine, factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await apply_sqlite_triggers(conn)
    yield engine, factory
    await engine.dispose()


async def _seed_raw(engine: AsyncEngine) -> dict[str, Any]:
    """Seed two firms, two households, and two plans via raw connection (no ORM bypass)."""
    firm_a, firm_b = uuid4(), uuid4()
    u_a1, u_a2, u_b1 = uuid4(), uuid4(), uuid4()
    team_a, team_b = uuid4(), uuid4()
    hh_a1, hh_a2, hh_b1 = uuid4(), uuid4(), uuid4()
    plan_a1, plan_a2, plan_b1 = uuid4(), uuid4(), uuid4()
    part_a1, part_a2, part_b1 = uuid4(), uuid4(), uuid4()
    appr_a1, appr_b1 = uuid4(), uuid4()
    dec_a1 = uuid4()
    doc_a1, doc_b1 = uuid4(), uuid4()
    ver_a1, ver_b1 = uuid4(), uuid4()
    audit_a1, audit_b1 = uuid4(), uuid4()
    cfg_a1, cfg_b1 = uuid4(), uuid4()
    job_a1, job_b1 = uuid4(), uuid4()
    sess_a1, sess_b1 = uuid4(), uuid4()
    now = datetime.now(UTC)
    exp = now + timedelta(hours=1)

    async with engine.begin() as conn:
        await conn.execute(
            insert(Firm),
            [
                {"id": firm_a, "name": "Alpha", "slug": "alpha", "is_active": True},
                {"id": firm_b, "name": "Beta", "slug": "beta", "is_active": True},
            ],
        )
        await conn.execute(
            insert(User),
            [
                {
                    "id": u_a1,
                    "firm_id": firm_a,
                    "email": "a1@alpha.test",
                    "full_name": "A1",
                    "default_user_group": "individual",
                    "mfa_enabled": True,
                    "is_active": True,
                },
                {
                    "id": u_a2,
                    "firm_id": firm_a,
                    "email": "a2@alpha.test",
                    "full_name": "A2",
                    "default_user_group": "individual",
                    "mfa_enabled": False,
                    "is_active": True,
                },
                {
                    "id": u_b1,
                    "firm_id": firm_b,
                    "email": "b1@beta.test",
                    "full_name": "B1",
                    "default_user_group": "individual",
                    "mfa_enabled": False,
                    "is_active": True,
                },
            ],
        )
        await conn.execute(
            insert(UserRole),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "user_id": u_a1,
                    "user_group": "individual",
                    "role_name": "client_primary",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_b,
                    "user_id": u_b1,
                    "user_group": "individual",
                    "role_name": "client_primary",
                },
            ],
        )
        await conn.execute(
            insert(AuthSession),
            [
                {
                    "id": sess_a1,
                    "firm_id": firm_a,
                    "user_id": u_a1,
                    "token_hash": "hash-a1",
                    "active_user_group": "individual",
                    "mfa_verified": True,
                    "expires_at": exp,
                },
                {
                    "id": sess_b1,
                    "firm_id": firm_b,
                    "user_id": u_b1,
                    "token_hash": "hash-b1",
                    "active_user_group": "individual",
                    "mfa_verified": False,
                    "expires_at": exp,
                },
            ],
        )
        await conn.execute(
            insert(AdvisorTeam),
            [
                {"id": team_a, "firm_id": firm_a, "name": "Team A", "lead_advisor_id": u_a2},
                {"id": team_b, "firm_id": firm_b, "name": "Team B", "lead_advisor_id": u_b1},
            ],
        )
        await conn.execute(
            insert(AdvisorTeamMembership),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "team_id": team_a,
                    "user_id": u_a2,
                    "team_role": "lead",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_b,
                    "team_id": team_b,
                    "user_id": u_b1,
                    "team_role": "lead",
                },
            ],
        )
        await conn.execute(
            insert(Household),
            [
                {"id": hh_a1, "firm_id": firm_a, "name": "HH A1", "tier": "hnw"},
                {"id": hh_a2, "firm_id": firm_a, "name": "HH A2", "tier": "hnw"},
                {"id": hh_b1, "firm_id": firm_b, "name": "HH B1", "tier": "hnw"},
            ],
        )
        await conn.execute(
            insert(HouseholdMembership),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "household_id": hh_a1,
                    "user_id": u_a1,
                    "relationship_role": "primary",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "household_id": hh_a2,
                    "user_id": u_a2,
                    "relationship_role": "primary",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_b,
                    "household_id": hh_b1,
                    "user_id": u_b1,
                    "relationship_role": "primary",
                },
            ],
        )
        await conn.execute(
            insert(HouseholdAdvisorAssignment),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "household_id": hh_a1,
                    "team_id": team_a,
                    "status": "active",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_b,
                    "household_id": hh_b1,
                    "team_id": team_b,
                    "status": "active",
                },
            ],
        )
        await conn.execute(
            insert(Plan),
            [
                {
                    "id": plan_a1,
                    "firm_id": firm_a,
                    "plan_name": "Plan A1",
                    "ein_encrypted": "e1",
                    "plan_type": "401k",
                    "fiduciary_type": "3_38",
                },
                {
                    "id": plan_a2,
                    "firm_id": firm_a,
                    "plan_name": "Plan A2",
                    "ein_encrypted": "e2",
                    "plan_type": "401k",
                    "fiduciary_type": "3_38",
                },
                {
                    "id": plan_b1,
                    "firm_id": firm_b,
                    "plan_name": "Plan B1",
                    "ein_encrypted": "e3",
                    "plan_type": "401k",
                    "fiduciary_type": "3_38",
                },
            ],
        )
        await conn.execute(
            insert(PlanAdvisorAssignment),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "plan_id": plan_a1,
                    "team_id": team_a,
                    "advisory_capacity": "3_38",
                    "status": "active",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_b,
                    "plan_id": plan_b1,
                    "team_id": team_b,
                    "advisory_capacity": "3_38",
                    "status": "active",
                },
            ],
        )
        await conn.execute(
            insert(PlanSponsorRole),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_a,
                    "plan_id": plan_a1,
                    "user_id": u_a1,
                    "sponsor_role": "admin",
                },
                {
                    "id": uuid4(),
                    "firm_id": firm_b,
                    "plan_id": plan_b1,
                    "user_id": u_b1,
                    "sponsor_role": "admin",
                },
            ],
        )
        await conn.execute(
            insert(Participant),
            [
                {
                    "id": part_a1,
                    "firm_id": firm_a,
                    "plan_id": plan_a1,
                    "user_id": u_a1,
                    "employment_status": "active",
                    "vested_balance": Decimal("1000.0000"),
                    "currency": "USD",
                },
                {
                    "id": part_a2,
                    "firm_id": firm_a,
                    "plan_id": plan_a2,
                    "user_id": u_a2,
                    "employment_status": "active",
                    "vested_balance": Decimal("2000.0000"),
                    "currency": "USD",
                },
                {
                    "id": part_b1,
                    "firm_id": firm_b,
                    "plan_id": plan_b1,
                    "user_id": u_b1,
                    "employment_status": "active",
                    "vested_balance": Decimal("3000.0000"),
                    "currency": "USD",
                },
            ],
        )
        await conn.execute(
            insert(Approval),
            [
                {
                    "id": appr_a1,
                    "firm_id": firm_a,
                    "workflow_type": "trade",
                    "target_type": "order",
                    "target_id": uuid4(),
                    "household_id": hh_a1,
                    "requester_id": u_a1,
                    "required_steps": 1,
                    "status": "pending",
                    "payload_snapshot": {},
                },
                {
                    "id": appr_b1,
                    "firm_id": firm_b,
                    "workflow_type": "trade",
                    "target_type": "order",
                    "target_id": uuid4(),
                    "household_id": hh_b1,
                    "requester_id": u_b1,
                    "required_steps": 1,
                    "status": "pending",
                    "payload_snapshot": {},
                },
            ],
        )
        await conn.execute(
            insert(ApprovalDecision),
            [
                {
                    "id": dec_a1,
                    "firm_id": firm_a,
                    "approval_id": appr_a1,
                    "step_number": 1,
                    "approver_id": u_a2,
                    "decision": "approved",
                },
            ],
        )
        await conn.execute(
            insert(EffectiveDatedConfig),
            [
                {
                    "id": cfg_a1,
                    "firm_id": firm_a,
                    "namespace": "sec",
                    "config_key": "ttl",
                    "config_value": {"v": 30},
                    "effective_from": date(2026, 1, 1),
                    "review_status": "NEEDS_EXPERT_REVIEW",
                },
                {
                    "id": cfg_b1,
                    "firm_id": firm_b,
                    "namespace": "sec",
                    "config_key": "ttl",
                    "config_value": {"v": 15},
                    "effective_from": date(2026, 1, 1),
                    "review_status": "NEEDS_EXPERT_REVIEW",
                },
            ],
        )
        await conn.execute(
            insert(AuditEvent),
            [
                {
                    "id": audit_a1,
                    "firm_id": firm_a,
                    "actor_id": u_a1,
                    "actor_role": "client_primary",
                    "action": "test.a",
                    "target_type": "household",
                    "target_id": hh_a1,
                    "household_id": hh_a1,
                },
                {
                    "id": audit_b1,
                    "firm_id": firm_b,
                    "actor_id": u_b1,
                    "actor_role": "client_primary",
                    "action": "test.b",
                    "target_type": "household",
                    "target_id": hh_b1,
                    "household_id": hh_b1,
                },
            ],
        )
        await conn.execute(
            insert(DocumentObject),
            [
                {
                    "id": doc_a1,
                    "firm_id": firm_a,
                    "title": "Doc A",
                    "category": "general",
                    "household_id": hh_a1,
                    "created_by": u_a1,
                },
                {
                    "id": doc_b1,
                    "firm_id": firm_b,
                    "title": "Doc B",
                    "category": "general",
                    "household_id": hh_b1,
                    "created_by": u_b1,
                },
            ],
        )
        await conn.execute(
            insert(DocumentVersion),
            [
                {
                    "id": ver_a1,
                    "firm_id": firm_a,
                    "document_id": doc_a1,
                    "version_number": 1,
                    "filename": "a.pdf",
                    "content_type": "application/pdf",
                    "storage_key": "k1",
                    "sha256": "0" * 64,
                    "size_bytes": 10,
                    "uploaded_by": u_a1,
                },
                {
                    "id": ver_b1,
                    "firm_id": firm_b,
                    "document_id": doc_b1,
                    "version_number": 1,
                    "filename": "b.pdf",
                    "content_type": "application/pdf",
                    "storage_key": "k2",
                    "sha256": "1" * 64,
                    "size_bytes": 10,
                    "uploaded_by": u_b1,
                },
            ],
        )
        await conn.execute(
            insert(BackgroundJob),
            [
                {
                    "id": job_a1,
                    "firm_id": firm_a,
                    "user_id": u_a1,
                    "job_type": "sync",
                    "status": "pending",
                    "payload": {},
                    "attempts": 0,
                },
                {
                    "id": job_b1,
                    "firm_id": firm_b,
                    "user_id": u_b1,
                    "job_type": "sync",
                    "status": "pending",
                    "payload": {},
                    "attempts": 0,
                },
            ],
        )

    return {
        "firm_a": firm_a,
        "firm_b": firm_b,
        "u_a1": u_a1,
        "u_a2": u_a2,
        "u_b1": u_b1,
        "hh_a1": hh_a1,
        "hh_a2": hh_a2,
        "hh_b1": hh_b1,
        "plan_a1": plan_a1,
        "plan_a2": plan_a2,
        "plan_b1": plan_b1,
        "part_a1": part_a1,
        "part_a2": part_a2,
        "part_b1": part_b1,
        "appr_a1": appr_a1,
        "appr_b1": appr_b1,
        "dec_a1": dec_a1,
        "doc_a1": doc_a1,
        "doc_b1": doc_b1,
        "ver_a1": ver_a1,
        "ver_b1": ver_b1,
        "audit_a1": audit_a1,
        "audit_b1": audit_b1,
        "cfg_a1": cfg_a1,
        "cfg_b1": cfg_b1,
        "job_a1": job_a1,
        "job_b1": job_b1,
        "sess_a1": sess_a1,
        "sess_b1": sess_b1,
    }


async def test_sqlite_pragmas_busy_timeout_and_foreign_keys(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Confirm busy_timeout=5000 and foreign_keys=1 are set on every SQLite connection."""
    engine, _ = db_env
    async with engine.connect() as conn:
        fk: int = (await conn.execute(text("PRAGMA foreign_keys"))).scalar_one()
        bt: int = (await conn.execute(text("PRAGMA busy_timeout"))).scalar_one()
        assert fk == 1
        assert bt == 5000


async def test_audit_events_update_and_delete_blocked_by_triggers(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """SQLite triggers block UPDATE and DELETE on audit_events."""
    engine, _ = db_env
    data = await _seed_raw(engine)

    async with engine.begin() as conn:
        with pytest.raises(IntegrityError, match="append-only"):
            await conn.execute(
                text("UPDATE audit_events SET action = 'tampered' WHERE id = :id"),
                {"id": data["audit_a1"].hex},
            )
        with pytest.raises(IntegrityError, match="append-only"):
            await conn.execute(
                text("DELETE FROM audit_events WHERE id = :id"),
                {"id": data["audit_a1"].hex},
            )


async def test_reads_session_get_bulk_and_raw_sql_for_all_models(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Verify firm/household/plan scoping on select, session.get, bulk writes, raw SQL."""
    engine, factory = db_env
    data = await _seed_raw(engine)

    async with factory() as session:
        # 1. Raw SQL is blocked in tenant-scoped sessions
        with (
            context_scope(firm_id=data["firm_a"], user_id=data["u_a1"]),
            pytest.raises(TenantContextError, match="Raw SQL is prohibited"),
        ):
            await session.execute(text("SELECT * FROM users"))

        # 2. Firm A user scoped ONLY to hh_a1 and plan_a1 (deny by default for hh_a2, plan_a2)
        with context_scope(
            firm_id=data["firm_a"],
            user_id=data["u_a1"],
            authorized_household_ids={data["hh_a1"]},
            authorized_plan_ids={data["plan_a1"]},
            authorized_participant_ids={data["part_a1"]},
        ):
            # session.get on cross-firm or unauthorized household/plan returns None
            assert await session.get(User, data["u_b1"]) is None
            assert await session.get(Household, data["hh_b1"]) is None
            assert await session.get(Household, data["hh_a2"]) is None
            assert await session.get(Plan, data["plan_b1"]) is None
            assert await session.get(Plan, data["plan_a2"]) is None
            assert await session.get(Participant, data["part_a2"]) is None
            assert await session.get(Approval, data["appr_b1"]) is None
            assert await session.get(AuditEvent, data["audit_b1"]) is None
            assert await session.get(DocumentObject, data["doc_b1"]) is None
            assert await session.get(EffectiveDatedConfig, data["cfg_b1"]) is None
            assert await session.get(BackgroundJob, data["job_b1"]) is None
            with pytest.raises(PermissionDeniedError):
                await session.get(AuthSession, data["sess_b1"])

            # Authorized reads succeed
            assert await session.get(Household, data["hh_a1"]) is not None
            assert await session.get(Plan, data["plan_a1"]) is not None
            assert await session.get(Participant, data["part_a1"]) is not None

            # List queries across all tenant-owned models return only Firm A / authorized rows
            assert len((await session.execute(select(User))).scalars().all()) == 2
            assert len((await session.execute(select(UserRole))).scalars().all()) == 1
            # AuthSession is unreachable by non-auth code
            with pytest.raises(PermissionDeniedError):
                await session.execute(select(AuthSession))
            assert len((await session.execute(select(AdvisorTeam))).scalars().all()) == 1
            assert len((await session.execute(select(AdvisorTeamMembership))).scalars().all()) == 1
            assert len((await session.execute(select(Household))).scalars().all()) == 1
            assert len((await session.execute(select(HouseholdMembership))).scalars().all()) == 1
            assert (
                len((await session.execute(select(HouseholdAdvisorAssignment))).scalars().all())
                == 1
            )
            assert len((await session.execute(select(Plan))).scalars().all()) == 1
            assert len((await session.execute(select(PlanAdvisorAssignment))).scalars().all()) == 1
            assert len((await session.execute(select(PlanSponsorRole))).scalars().all()) == 1
            assert len((await session.execute(select(Participant))).scalars().all()) == 1
            assert len((await session.execute(select(Approval))).scalars().all()) == 1
            assert len((await session.execute(select(ApprovalDecision))).scalars().all()) == 1
            assert len((await session.execute(select(EffectiveDatedConfig))).scalars().all()) == 1
            assert len((await session.execute(select(AuditEvent))).scalars().all()) == 1
            assert len((await session.execute(select(DocumentObject))).scalars().all()) == 1
            assert len((await session.execute(select(DocumentVersion))).scalars().all()) == 1
            assert len((await session.execute(select(BackgroundJob))).scalars().all()) == 1

            # Bulk UPDATE/DELETE are unconditionally prohibited by session hooks
            with pytest.raises(PermissionDeniedError, match="Bulk insert/update/delete"):
                await session.execute(
                    update(Household).where(Household.id == data["hh_a2"]).values(tier="tampered")
                )
            with pytest.raises(PermissionDeniedError, match="Bulk insert/update/delete"):
                await session.execute(
                    delete(Household).where(Household.id == data["hh_a2"])
                )
            with pytest.raises(PermissionDeniedError, match="Bulk insert/update/delete"):
                await session.execute(delete(Plan).where(Plan.id == data["plan_b1"]))


async def test_writes_blocked_across_firms_households_and_plans(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Verify ORM inserts are blocked by central before_flush for cross-firm/household/plan."""
    engine, factory = db_env
    data = await _seed_raw(engine)

    async with factory() as session:
        with context_scope(
            firm_id=data["firm_a"],
            user_id=data["u_a1"],
            roles={"firm_admin"},
            authorized_household_ids={data["hh_a1"]},
            authorized_plan_ids={data["plan_a1"]},
        ):
            # Cross-firm insert blocked
            session.add(
                Household(firm_id=data["firm_b"], name="Illegal Firm B HH")
            )
            with pytest.raises(PermissionDeniedError, match="Cross-firm write denied"):
                await session.flush()
            await session.rollback()

            # Cross-household insert blocked
            session.add(
                HouseholdMembership(
                    firm_id=data["firm_a"],
                    household_id=data["hh_a2"],
                    user_id=data["u_a1"],
                    relationship_role="spouse",
                )
            )
            with pytest.raises(PermissionDeniedError, match="Cross-household write denied"):
                await session.flush()
            await session.rollback()

            # Cross-plan insert blocked
            session.add(
                Participant(
                    firm_id=data["firm_a"],
                    plan_id=data["plan_a2"],
                    user_id=data["u_a1"],
                    employment_status="active",
                    vested_balance=Decimal("100.0000"),
                )
            )
            with pytest.raises(PermissionDeniedError, match="Cross-plan/participant write denied"):
                await session.flush()
            await session.rollback()


async def test_preauth_narrow_lookups(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Verify narrow pre-auth functions resolve firm_id/user_id without exposing other firms."""
    engine, factory = db_env
    data = await _seed_raw(engine)

    async with factory() as session:
        repo = ScopedRepository(session)
        login_res = await lookup_user_for_login(
            repo, firm_slug="alpha", verified_email="a1@alpha.test"
        )
        assert login_res is not None
        assert login_res.firm_id == data["firm_a"]
        assert login_res.user_id == data["u_a1"]
        assert "client_primary" in login_res.roles

        # Wrong firm_slug for email returns None
        wrong_firm = await lookup_user_for_login(
            repo, firm_slug="beta", verified_email="a1@alpha.test"
        )
        assert wrong_firm is None

        sess_res = await lookup_session_by_token(repo, token_hash="hash-a1")
        assert sess_res is not None
        assert sess_res.firm_id == data["firm_a"]
        assert sess_res.mfa_verified is True
