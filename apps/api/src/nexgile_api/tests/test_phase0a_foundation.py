"""Phase 0A foundation tests: fail-closed context, composite FKs, triggers, storage, jobs."""

import logging
from collections.abc import AsyncIterator
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from nexgile_api.adapters.notifications import LogEmailAdapter, LogSMSAdapter
from nexgile_api.adapters.storage import LocalStorageAdapter
from nexgile_api.core.cache import InMemoryCache, InMemoryRateLimiter
from nexgile_api.core.context import context_scope
from nexgile_api.core.db import (
    Base,
    NexgileAsyncSession,
    create_engine_and_sessionmaker,
    mark_interrupted_jobs,
)
from nexgile_api.core.decimal_utils import MoneyDecimal
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError, ValidationError
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.core.triggers import apply_sqlite_triggers
from nexgile_api.modules.advisor import models as _advisor_models  # noqa: F401
from nexgile_api.modules.approvals.models import Approval, ApprovalDecision
from nexgile_api.modules.audit import models as _audit_models  # noqa: F401
from nexgile_api.modules.configs import models as _configs_models  # noqa: F401
from nexgile_api.modules.documents.service import (
    add_document_version,
    create_document_with_version,
    download_document_version,
)
from nexgile_api.modules.households.models import Household, HouseholdMembership
from nexgile_api.modules.identity.models import Firm, User, UserRole
from nexgile_api.modules.jobs.service import (
    enqueue_job,
    execute_job,
    register_job_handler,
)
from nexgile_api.modules.plans.models import Participant, Plan, PlanSponsorRole
from nexgile_api.modules.plans.service import (
    get_household_aggregatable_participants,
    get_plan_aggregate_metrics,
    get_plan_census,
)


@pytest.fixture
async def db_env(
    tmp_path: Path,
) -> AsyncIterator[tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]]]:
    """Create an isolated SQLite DB with all tables, FKs, and triggers."""
    db_file = tmp_path / "test_phase0a.db"
    engine, factory = create_engine_and_sessionmaker(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await apply_sqlite_triggers(conn)

    yield engine, factory
    await engine.dispose()


async def _seed_two_firms(engine: AsyncEngine) -> dict[str, Any]:
    firm_a, firm_b = uuid4(), uuid4()
    u_a1, u_a2, u_b1 = uuid4(), uuid4(), uuid4()
    async with engine.begin() as conn:
        await conn.execute(
            insert(Firm),
            [
                {"id": firm_a, "name": "Alpha Wealth", "slug": "alpha-wealth", "is_active": True},
                {"id": firm_b, "name": "Beta Capital", "slug": "beta-capital", "is_active": True},
            ],
        )
        await conn.execute(
            insert(User),
            [
                {
                    "id": u_a1,
                    "firm_id": firm_a,
                    "email": "alice@alpha.test",
                    "full_name": "Alice Alpha",
                    "default_user_group": "individual",
                    "mfa_enabled": False,
                    "is_active": True,
                },
                {
                    "id": u_a2,
                    "firm_id": firm_a,
                    "email": "bob@alpha.test",
                    "full_name": "Bob Alpha",
                    "default_user_group": "individual",
                    "mfa_enabled": False,
                    "is_active": True,
                },
                {
                    "id": u_b1,
                    "firm_id": firm_b,
                    "email": "carol@beta.test",
                    "full_name": "Carol Beta",
                    "default_user_group": "individual",
                    "mfa_enabled": False,
                    "is_active": True,
                },
            ],
        )
    return {
        "firm_a": firm_a,
        "firm_b": firm_b,
        "u_a1": u_a1,
        "u_a2": u_a2,
        "u_b1": u_b1,
    }


async def test_reused_session_without_context_fails_closed(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """A pooled/reused session without firm_id context must fail closed."""
    engine, factory = db_env
    await _seed_two_firms(engine)

    async with factory() as session:
        with pytest.raises(TenantContextError):
            await session.execute(select(User))


async def test_cross_firm_isolation(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Firm B context cannot see Firm A rows."""
    engine, factory = db_env
    data = await _seed_two_firms(engine)

    async with factory() as session:
        with context_scope(firm_id=data["firm_b"], user_id=data["u_b1"]):
            users = (await session.execute(select(User))).scalars().all()
            assert len(users) == 1
            assert users[0].email == "carol@beta.test"

        with context_scope(firm_id=data["firm_a"], user_id=data["u_a1"]):
            users = (await session.execute(select(User))).scalars().all()
            assert len(users) == 2


async def test_composite_fk_blocks_cross_firm_reference(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Composite FK (firm_id, user_id) prevents referencing another firm's user."""
    engine, _ = db_env
    data = await _seed_two_firms(engine)

    async with engine.begin() as conn:
        with pytest.raises(IntegrityError):
            await conn.execute(
                insert(UserRole),
                [
                    {
                        "id": uuid4(),
                        "firm_id": data["firm_b"],
                        "user_id": data["u_a1"],
                        "user_group": "individual",
                        "role_name": "client_primary",
                    }
                ],
            )


async def test_sqlite_triggers_self_approval_and_immutable_requester(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """SQLite triggers block self-approval and requester_id mutation."""
    engine, _ = db_env
    data = await _seed_two_firms(engine)
    firm_id = data["firm_a"]
    u1_id = data["u_a1"]
    u2_id = data["u_a2"]
    appr_id = uuid4()

    async with engine.begin() as conn:
        await conn.execute(
            insert(Approval),
            [
                {
                    "id": appr_id,
                    "firm_id": firm_id,
                    "workflow_type": "trade",
                    "target_type": "order",
                    "target_id": uuid4(),
                    "requester_id": u1_id,
                    "required_steps": 1,
                    "status": "pending",
                    "payload_snapshot": {},
                }
            ],
        )

        with pytest.raises(IntegrityError, match="Requester cannot approve"):
            await conn.execute(
                insert(ApprovalDecision),
                [
                    {
                        "id": uuid4(),
                        "firm_id": firm_id,
                        "approval_id": appr_id,
                        "step_number": 1,
                        "approver_id": u1_id,
                        "decision": "approved",
                    }
                ],
            )

        with pytest.raises(IntegrityError, match="immutable"):
            await conn.execute(
                text("UPDATE approvals SET requester_id = :new_uid WHERE id = :aid"),
                {"new_uid": u2_id.hex, "aid": appr_id.hex},
            )


async def test_participant_aggregation_defaults_false_and_plan_scopes(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """Participant household aggregation defaults False; small-group aggregates suppressed."""
    engine, factory = db_env
    data = await _seed_two_firms(engine)
    firm_id = data["firm_a"]
    u1_id = data["u_a1"]
    u2_id = data["u_a2"]
    hh_id = uuid4()
    plan_id = uuid4()
    part_id = uuid4()

    async with engine.begin() as conn:
        await conn.execute(
            insert(Household),
            [{"id": hh_id, "firm_id": firm_id, "name": "Alpha Household", "tier": "standard"}],
        )
        await conn.execute(
            insert(HouseholdMembership),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_id,
                    "household_id": hh_id,
                    "user_id": u1_id,
                    "relationship_role": "primary",
                }
            ],
        )
        await conn.execute(
            insert(Plan),
            [
                {
                    "id": plan_id,
                    "firm_id": firm_id,
                    "plan_name": "Acme 401(k)",
                    "ein_encrypted": "enc:12-3456789",
                    "plan_type": "401k",
                    "fiduciary_type": "3_38",
                }
            ],
        )
        await conn.execute(
            insert(Participant),
            [
                {
                    "id": part_id,
                    "firm_id": firm_id,
                    "plan_id": plan_id,
                    "user_id": u1_id,
                    "employment_status": "active",
                    "vested_balance": Decimal("50000.0000"),
                    "currency": "USD",
                }
            ],
        )
        await conn.execute(
            insert(PlanSponsorRole),
            [
                {
                    "id": uuid4(),
                    "firm_id": firm_id,
                    "plan_id": plan_id,
                    "user_id": u2_id,
                    "sponsor_role": "fiduciary",
                }
            ],
        )

    async with factory() as session:
        repo = ScopedRepository(session)
        with context_scope(
            firm_id=firm_id,
            user_id=u2_id,
            authorized_household_ids={hh_id},
            authorized_plan_ids={plan_id},
        ):
            agg_parts = await get_household_aggregatable_participants(
                repo, household_id=hh_id
            )
            assert agg_parts == []

            metrics = await get_plan_aggregate_metrics(repo, plan_id=plan_id)
            assert metrics.participant_count == 1
            assert metrics.suppressed is True
            assert metrics.total_vested_balance is None

            census = await get_plan_census(repo, plan_id=plan_id)
            assert len(census) == 1
            assert census[0].employment_status == "active"

        with (
            context_scope(firm_id=firm_id, user_id=u1_id, authorized_plan_ids={plan_id}),
            pytest.raises(PermissionDeniedError),
        ):
            await get_plan_aggregate_metrics(repo, plan_id=plan_id)


async def test_local_storage_versioning_and_permission_check(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
    tmp_path: Path,
) -> None:
    """Documents store versions outside web root and check permissions on every download."""
    engine, factory = db_env
    data = await _seed_two_firms(engine)
    firm_id = data["firm_a"]
    u1_id = data["u_a1"]
    u2_id = data["u_a2"]
    hh_id = uuid4()

    async with engine.begin() as conn:
        await conn.execute(
            insert(Household),
            [{"id": hh_id, "firm_id": firm_id, "name": "Doc HH", "tier": "standard"}],
        )

    storage = LocalStorageAdapter(tmp_path / "private_storage")

    with pytest.raises(ValidationError):
        storage.get_bytes("../../etc/passwd")

    async with factory() as session:
        repo = ScopedRepository(session)
        with context_scope(
            firm_id=firm_id,
            user_id=u1_id,
            authorized_household_ids={hh_id},
        ):
            doc, v1 = await create_document_with_version(
                repo,
                storage,
                title="IPS Statement",
                filename="ips.pdf",
                content_type="application/pdf",
                data=b"version-1-bytes",
                household_id=hh_id,
            )
            v2 = await add_document_version(
                repo,
                storage,
                document_id=doc.id,
                filename="ips.pdf",
                content_type="application/pdf",
                data=b"version-2-bytes",
            )
            assert v1.version_number == 1
            assert v2.version_number == 2

            ver, content = await download_document_version(
                repo, storage, document_id=doc.id, version_number=2
            )
            assert ver.sha256 == v2.sha256
            assert content == b"version-2-bytes"
            doc_id = doc.id
            await repo.commit()

        # Unauthorized user u2 (not in hh_id) cannot see or download the document
        from nexgile_api.core.errors import NotFoundError

        with (
            context_scope(firm_id=firm_id, user_id=u2_id),
            pytest.raises((PermissionDeniedError, NotFoundError)),
        ):
            await download_document_version(
                repo, storage, document_id=doc_id, version_number=2
            )


async def test_background_jobs_context_failure_and_retry(
    db_env: tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]],
) -> None:
    """SQLite background jobs preserve firm/user context, record failures, and support retry."""
    engine, factory = db_env
    data = await _seed_two_firms(engine)
    firm_id = data["firm_a"]
    u1_id = data["u_a1"]

    calls = 0

    async def flaky_handler(_repo: ScopedRepository, payload: dict[str, Any]) -> None:
        nonlocal calls
        calls += 1
        if payload.get("fail_first") and calls == 1:
            raise RuntimeError("transient error")

    register_job_handler("test_flaky", flaky_handler)

    async with factory() as session:
        repo = ScopedRepository(session)
        with context_scope(firm_id=firm_id, user_id=u1_id):
            job = await enqueue_job(
                repo, job_type="test_flaky", payload={"fail_first": True}
            )
            failed = await execute_job(repo, job_id=job.id)
            assert failed.status == "failed"
            assert failed.attempts == 1
            assert "transient error" in (failed.error_message or "")

            retried = await execute_job(repo, job_id=job.id)
            assert retried.status == "completed"
            assert retried.attempts == 2

            retried.status = "running"
            await repo.commit()

    recovered = await mark_interrupted_jobs(engine)
    assert recovered == 1


def test_decimal_cache_rate_limiter_and_log_notifications(caplog: pytest.LogCaptureFixture) -> None:
    """Verify MoneyDecimal rejects float, in-memory cache/rate-limiter work, and adapters log."""

    class MoneyOut(BaseModel):
        amount: MoneyDecimal

    with pytest.raises(PydanticValidationError):
        MoneyOut.model_validate({"amount": 12.34})

    serialized = MoneyOut.model_validate({"amount": "12.3456"}).model_dump_json()
    assert '"12.3456"' in serialized

    cache = InMemoryCache()
    cache.set("k", "v", ttl_seconds=60)
    assert cache.get("k") == "v"

    limiter = InMemoryRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is True
    assert limiter.allow("127.0.0.1") is False

    with caplog.at_level(logging.INFO):
        LogEmailAdapter().send_email(
            to_address="test@example.test", subject="Hello", body="Test body"
        )
        LogSMSAdapter().send_sms(to_number="+15550000000", message="Test SMS")
    assert "MOCK_EMAIL_SENT" in caplog.text
    assert "MOCK_SMS_SENT" in caplog.text
