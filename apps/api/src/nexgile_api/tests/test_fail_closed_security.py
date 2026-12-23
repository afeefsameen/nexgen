"""Security tests for fail-open gaps in core/db.py (run before and after fix)."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlalchemy.orm import Session, aliased

from nexgile_api.core.context import context_scope
from nexgile_api.core.db import Base, NexgileAsyncSession, create_engine_and_sessionmaker
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError
from nexgile_api.core.triggers import apply_sqlite_triggers
from nexgile_api.modules.advisor import models as _advisor_models  # noqa: F401
from nexgile_api.modules.approvals import models as _approvals_models  # noqa: F401
from nexgile_api.modules.audit import models as _audit_models  # noqa: F401
from nexgile_api.modules.configs import models as _configs_models  # noqa: F401
from nexgile_api.modules.documents import models as _documents_models  # noqa: F401
from nexgile_api.modules.households.models import Household
from nexgile_api.modules.identity.models import AuthSession, Firm, User, UserRole
from nexgile_api.modules.jobs import models as _jobs_models  # noqa: F401
from nexgile_api.modules.plans.models import Plan


@pytest.fixture
async def sec_env(
    tmp_path: Path,
) -> AsyncIterator[tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]]]:
    db_file = tmp_path / "test_sec.db"
    engine, factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await apply_sqlite_triggers(conn)

    firm_a, firm_b = uuid4(), uuid4()
    u_a1, u_b1 = uuid4(), uuid4()
    hh_a1, hh_b1 = uuid4(), uuid4()
    plan_a1, plan_b1 = uuid4(), uuid4()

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
            insert(Household),
            [
                {"id": hh_a1, "firm_id": firm_a, "name": "HH A1", "tier": "hnw"},
                {"id": hh_b1, "firm_id": firm_b, "name": "HH B1", "tier": "hnw"},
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
                    "id": plan_b1,
                    "firm_id": firm_b,
                    "plan_name": "Plan B1",
                    "ein_encrypted": "e2",
                    "plan_type": "401k",
                    "fiduciary_type": "3_38",
                },
            ],
        )

    yield engine, factory, {
        "firm_a": firm_a,
        "firm_b": firm_b,
        "u_a1": u_a1,
        "u_b1": u_b1,
        "hh_a1": hh_a1,
        "hh_b1": hh_b1,
        "plan_a1": plan_a1,
        "plan_b1": plan_b1,
    }
    await engine.dispose()


async def test_select_count_select_from_without_context_blocked(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """select(func.count()).select_from(Model) without context must fail closed."""
    _, factory, _ = sec_env
    async with factory() as session:
        with pytest.raises(TenantContextError):
            await session.execute(select(func.count()).select_from(Household))


async def test_table_level_select_blocked(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """Table-level select(Model.__table__) must be rejected."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises((TenantContextError, PermissionDeniedError)),
        ):
            await session.execute(select(Household.__table__))


async def test_session_connection_raw_sql_blocked_or_unavailable(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """session.connection() raw SQL must not bypass tenant scoping."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(firm_id=data["firm_a"], user_id=data["u_a1"]),
            pytest.raises((TenantContextError, PermissionDeniedError)),
        ):
            conn = await session.connection()
            await conn.execute(text("SELECT * FROM households"))


async def test_orm_core_insert_into_another_firm_blocked(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """insert(Model).values(firm_id=other_firm) must be blocked."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises((TenantContextError, PermissionDeniedError)),
        ):
            await session.execute(
                insert(Household).values(
                    id=uuid4(),
                    firm_id=data["firm_b"],
                    name="Cross-Firm Insert",
                    tier="hnw",
                )
            )


async def test_bulk_update_of_scope_columns_blocked(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """Bulk update of firm_id, household_id, or plan_id must be blocked."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises((TenantContextError, PermissionDeniedError)),
        ):
            await session.execute(
                update(Household)
                .where(Household.id == data["hh_a1"])
                .values(firm_id=data["firm_b"])
            )


async def test_user_cannot_grant_themselves_a_role(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """A user must never be able to grant themselves a role."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                roles={"client_primary"},
            ),
            pytest.raises(PermissionDeniedError),
        ):
            session.add(
                UserRole(
                    firm_id=data["firm_a"],
                    user_id=data["u_a1"],
                    user_group="internal",
                    role_name="compliance_officer",
                )
            )
            await session.flush()


async def test_compliance_bulk_delete_blocked(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """Compliance is firm-wide read-only; bulk delete must be blocked."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                roles={"compliance_officer"},
                is_firm_wide_compliance=True,
            ),
            pytest.raises(PermissionDeniedError),
        ):
            await session.execute(delete(Household).where(Household.id == data["hh_a1"]))


async def test_sessions_unreachable_by_non_auth_code(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """AuthSession table is reachable only by auth code."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                roles={"compliance_officer"},
                is_firm_wide_compliance=True,
            ),
            pytest.raises(PermissionDeniedError),
        ):
            await session.execute(select(AuthSession))


async def test_subquery_rejected(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """Subqueries are rejected by session hooks."""
    _, factory, data = sec_env
    async with factory() as session:
        subq = select(Household.id).subquery()
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises(PermissionDeniedError, match="Subqueries are prohibited"),
        ):
            await session.execute(select(Household).where(Household.id.in_(select(subq.c.id))))


async def test_table_alias_rejected(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """Table aliases are rejected by session hooks."""
    _, factory, data = sec_env
    async with factory() as session:
        hh_alias = aliased(Household)
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises(PermissionDeniedError, match="Table aliases are prohibited"),
        ):
            await session.execute(select(hh_alias))


async def test_bulk_by_primary_key_rejected(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """Bulk update/delete even by primary key is rejected by session hooks."""
    _, factory, data = sec_env
    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises(PermissionDeniedError, match="Bulk insert/update/delete is prohibited"),
        ):
            await session.execute(
                update(Household).where(Household.id == data["hh_a1"]).values(tier="vip")
            )


async def test_bulk_insert_mappings_rejected(
    sec_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession], dict[str, Any]],
) -> None:
    """run_sync / bulk_insert_mappings is blocked."""
    _, factory, data = sec_env

    def _bulk_insert(sync_session: Session) -> None:
        sync_session.bulk_insert_mappings(
            Household,
            [{"id": uuid4(), "firm_id": data["firm_b"], "name": "X", "tier": "hnw"}],
        )

    async with factory() as session:
        with (
            context_scope(
                firm_id=data["firm_a"],
                user_id=data["u_a1"],
                authorized_household_ids={data["hh_a1"]},
            ),
            pytest.raises(TenantContextError, match="run_sync"),
        ):
            await session.run_sync(_bulk_insert)
