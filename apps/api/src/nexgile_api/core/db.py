"""Async SQLite database engine, session factory, and central deny-by-default scoping."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import TextClause, Uuid, event, or_
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, with_loader_criteria

from nexgile_api.core.config import get_settings
from nexgile_api.core.context import ExecutionContext, get_context, is_in_preauth_lookup
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


class FirmScopedMixin:
    """Mixin for all tenant-owned tables carrying firm_id."""

    firm_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)


def _enable_sqlite_pragmas(dbapi_conn: Any, _connection_record: Any) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def _apply_relationship_criteria(statement: Any, cls: type[Any], ctx: ExecutionContext) -> Any:
    """Return a SQLAlchemy loader/where criterion for household/plan/participant scope."""
    table_name = getattr(cls, "__tablename__", "")
    hh_ids = tuple(ctx.authorized_household_ids)
    plan_ids = tuple(ctx.authorized_plan_ids)
    part_ids = tuple(ctx.authorized_participant_ids)

    if table_name == "households":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: c.id.in_(hh_ids),
                include_aliases=True,
            )
        )
    if table_name in {"household_memberships", "household_advisor_assignments"}:
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: c.household_id.in_(hh_ids),
                include_aliases=True,
            )
        )
    if table_name == "plans":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: c.id.in_(plan_ids),
                include_aliases=True,
            )
        )
    if table_name in {"plan_advisor_assignments", "plan_sponsor_roles"}:
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: c.plan_id.in_(plan_ids),
                include_aliases=True,
            )
        )
    if table_name == "participants":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: or_(
                    c.plan_id.in_(plan_ids),
                    c.id.in_(part_ids),
                ),
                include_aliases=True,
            )
        )
    if table_name in {"approvals", "audit_events"}:
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: or_(
                    c.household_id.in_(hh_ids),
                    c.plan_id.in_(plan_ids),
                    c.participant_id.in_(part_ids),
                ),
                include_aliases=True,
            )
        )
    if table_name == "document_objects":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: or_(
                    c.household_id.in_(hh_ids),
                    c.plan_id.in_(plan_ids),
                ),
                include_aliases=True,
            )
        )
    return statement


@event.listens_for(Session, "do_orm_execute")
def _enforce_tenant_and_relationship_scope(execute_state: Any) -> None:
    """Central deny-by-default filter for ORM SELECT, UPDATE, DELETE, and raw SQL."""
    if is_in_preauth_lookup():
        return

    if isinstance(execute_state.statement, TextClause):
        raise TenantContextError(
            "Raw SQL is prohibited in tenant-scoped sessions; use scoped ORM queries"
        )

    if execute_state.is_column_load or execute_state.is_relationship_load:
        return

    mappers = getattr(execute_state, "all_mappers", ())
    touches_tenant_model = any(issubclass(m.class_, FirmScopedMixin) for m in mappers)
    if not touches_tenant_model:
        return

    ctx = get_context()
    if ctx.firm_id is None:
        raise TenantContextError(
            "Refusing tenant-scoped query without firm_id in ExecutionContext"
        )

    firm_id = ctx.firm_id
    stmt = execute_state.statement.options(
        with_loader_criteria(
            FirmScopedMixin,
            lambda cls: cls.firm_id == firm_id,
            include_aliases=True,
        )
    )

    if not ctx.is_firm_wide_compliance:
        for mapper in mappers:
            if issubclass(mapper.class_, FirmScopedMixin):
                stmt = _apply_relationship_criteria(stmt, mapper.class_, ctx)

    execute_state.statement = stmt


def _check_write_object_scope(obj: Any, ctx: ExecutionContext) -> None:
    """Verify firm_id and household/plan/participant scope on ORM inserts/updates/deletes."""
    if not isinstance(obj, FirmScopedMixin):
        return

    if ctx.firm_id is None:
        raise TenantContextError("Refusing tenant-scoped write without firm_id in ExecutionContext")

    if obj.firm_id != ctx.firm_id:
        raise PermissionDeniedError("Cross-firm write denied")

    if ctx.is_firm_wide_compliance:
        return

    table_name = getattr(obj, "__tablename__", "")
    raw: Any = obj
    if table_name == "households":
        if raw.id not in ctx.authorized_household_ids:
            raise PermissionDeniedError("Cross-household write denied")
    elif table_name in {"household_memberships", "household_advisor_assignments"}:
        if raw.household_id not in ctx.authorized_household_ids:
            raise PermissionDeniedError("Cross-household write denied")
    elif table_name == "plans":
        if raw.id not in ctx.authorized_plan_ids:
            raise PermissionDeniedError("Cross-plan write denied")
    elif table_name in {"plan_advisor_assignments", "plan_sponsor_roles"}:
        if raw.plan_id not in ctx.authorized_plan_ids:
            raise PermissionDeniedError("Cross-plan write denied")
    elif table_name == "participants":
        if (
            raw.plan_id not in ctx.authorized_plan_ids
            and raw.id not in ctx.authorized_participant_ids
        ):
            raise PermissionDeniedError("Cross-plan/participant write denied")
    elif table_name in {"approvals", "audit_events"}:
        hh_ok = raw.household_id is not None and raw.household_id in ctx.authorized_household_ids
        plan_ok = raw.plan_id is not None and raw.plan_id in ctx.authorized_plan_ids
        part_ok = (
            raw.participant_id is not None and raw.participant_id in ctx.authorized_participant_ids
        )
        if not (hh_ok or plan_ok or part_ok):
            raise PermissionDeniedError("Write outside authorized household/plan/participant scope")
    elif table_name == "document_objects":
        hh_ok = raw.household_id is not None and raw.household_id in ctx.authorized_household_ids
        plan_ok = raw.plan_id is not None and raw.plan_id in ctx.authorized_plan_ids
        if not (hh_ok or plan_ok):
            raise PermissionDeniedError("Document write outside authorized household/plan scope")


@event.listens_for(Session, "before_flush")
def _enforce_write_scope(session: Session, _flush_context: Any, _instances: Any) -> None:
    """Enforce firm and relationship scope on every ORM insert, update, and delete."""
    if is_in_preauth_lookup():
        raise PermissionDeniedError("Writes are prohibited inside pre-auth lookup scope")

    ctx = get_context()
    for obj in (*session.new, *session.dirty, *session.deleted):
        _check_write_object_scope(obj, ctx)


def create_engine_and_sessionmaker(
    database_url: str | None = None,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    """Create an async SQLAlchemy engine and session factory for SQLite."""
    url = database_url or get_settings().database_url
    if url.startswith("sqlite") and ":memory:" not in url:
        db_path_str = url.split("///", 1)[-1]
        if db_path_str:
            Path(db_path_str).parent.mkdir(parents=True, exist_ok=True)

    engine = create_async_engine(url, echo=False, future=True)
    event.listen(engine.sync_engine, "connect", _enable_sqlite_pragmas)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=True,
        autoflush=False,
    )
    return engine, session_factory


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Return the singleton async engine."""
    global _engine, _session_factory
    if _engine is None:
        _engine, _session_factory = create_engine_and_sessionmaker()
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the singleton async session factory."""
    global _engine, _session_factory
    if _session_factory is None:
        _engine, _session_factory = create_engine_and_sessionmaker()
    return _session_factory


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an AsyncSession."""
    factory = get_session_factory()
    async with factory() as session:
        yield session
