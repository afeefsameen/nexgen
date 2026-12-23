"""Async SQLite database engine, session factory, and strict fail-closed session hooks."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Alias,
    Delete,
    Insert,
    ScalarSelect,
    Select,
    Subquery,
    Table,
    TextClause,
    Update,
    Uuid,
    event,
    inspect,
    or_,
    text,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, with_loader_criteria
from sqlalchemy.orm.util import AliasedClass
from sqlalchemy.sql import visitors

from nexgile_api.core.config import get_settings
from nexgile_api.core.context import ExecutionContext, get_context, is_in_preauth_lookup
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError
from nexgile_api.core.policies import MODEL_POLICIES


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


class FirmScopedMixin:
    """Mixin for all tenant-owned tables carrying firm_id."""

    firm_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)


class NexgileAsyncSession(AsyncSession):
    """AsyncSession subclass blocking direct connection(), sync_session, and run_sync()."""

    async def connection(self, **kw: Any) -> Any:  # type: ignore[override]
        raise TenantContextError(
            "Direct session.connection() is prohibited; use ScopedRepository"
        )

    async def run_sync(self, fn: Any, *arg: Any, **kw: Any) -> Any:
        raise TenantContextError(
            "Direct session.run_sync() is prohibited; use ScopedRepository"
        )


def _enable_sqlite_pragmas(dbapi_conn: Any, _connection_record: Any) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def _role_allows(allowed_roles: frozenset[str], ctx: ExecutionContext) -> bool:
    if not allowed_roles:
        return False
    if "*" in allowed_roles:
        return True
    if "auth_service" in allowed_roles and ctx.is_auth_service:
        return True
    return bool(allowed_roles & ctx.roles)


def _extract_target_tables(statement: Any) -> set[Table]:
    tables: set[Table] = set()
    for node in visitors.iterate(statement):
        if isinstance(node, Table):
            tables.add(node)
    return tables


def _has_forbidden_construct(statement: Any, *, has_mappers: bool) -> str | None:
    """Reject subqueries, table aliases, and raw Table column selects."""
    if isinstance(statement, Select) and not has_mappers:
        raw_cols = getattr(statement, "_raw_columns", ())
        if any(isinstance(col, Table) for col in raw_cols):
            return "Table-level select is prohibited; use ScopedRepository"

    for node in visitors.iterate(statement):
        if isinstance(node, (Subquery, ScalarSelect)) or (
            node is not statement and isinstance(node, Select)
        ):
            return "Subqueries are prohibited in repository statements"
        if isinstance(node, (Alias, AliasedClass)):
            return "Table aliases are prohibited in repository statements"
    return None


def _apply_relationship_criteria(statement: Any, cls: type[Any], ctx: ExecutionContext) -> Any:
    """Return a SQLAlchemy loader criterion for household/plan/participant scope."""
    table_name = getattr(cls, "__tablename__", "")
    hh_ids = tuple(ctx.authorized_household_ids)
    plan_ids = tuple(ctx.authorized_plan_ids)
    part_ids = tuple(ctx.authorized_participant_ids)

    if table_name == "households":
        return statement.options(
            with_loader_criteria(cls, lambda c: c.id.in_(hh_ids), include_aliases=True)
        )
    if table_name in {"household_memberships", "household_advisor_assignments"}:
        return statement.options(
            with_loader_criteria(cls, lambda c: c.household_id.in_(hh_ids), include_aliases=True)
        )
    if table_name == "plans":
        return statement.options(
            with_loader_criteria(cls, lambda c: c.id.in_(plan_ids), include_aliases=True)
        )
    if table_name in {"plan_advisor_assignments", "plan_sponsor_roles"}:
        return statement.options(
            with_loader_criteria(cls, lambda c: c.plan_id.in_(plan_ids), include_aliases=True)
        )
    if table_name == "participants":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: or_(c.plan_id.in_(plan_ids), c.id.in_(part_ids)),
                include_aliases=True,
            )
        )
    if table_name in {"approvals", "audit_events", "accounts"}:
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
    if table_name == "goals":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: or_(
                    c.household_id.in_(hh_ids),
                    c.participant_id.in_(part_ids),
                ),
                include_aliases=True,
            )
        )
    if table_name == "portfolios":
        return statement.options(
            with_loader_criteria(cls, lambda c: c.household_id.in_(hh_ids), include_aliases=True)
        )
    if table_name == "document_objects":
        return statement.options(
            with_loader_criteria(
                cls,
                lambda c: or_(c.household_id.in_(hh_ids), c.plan_id.in_(plan_ids)),
                include_aliases=True,
            )
        )
    return statement


@event.listens_for(Session, "do_orm_execute")
def _enforce_tenant_and_relationship_scope(execute_state: Any) -> None:
    """Fail-closed guard: reject bulk DML, raw SQL, subqueries, aliases, and unscoped reads."""
    stmt = execute_state.statement

    if is_in_preauth_lookup():
        if not isinstance(stmt, Select):
            raise PermissionDeniedError("Only SELECT is permitted in pre-auth lookup")
        return

    if isinstance(stmt, TextClause):
        raise TenantContextError(
            "Raw SQL is prohibited in tenant-scoped sessions; use ScopedRepository"
        )

    # Reject all bulk insert/update/delete (including bulk-by-PK and bulk_insert_mappings)
    if isinstance(stmt, (Insert, Update, Delete)) or (
        execute_state.is_insert or execute_state.is_update or execute_state.is_delete
    ):
        raise PermissionDeniedError(
            "Bulk insert/update/delete is prohibited; use ScopedRepository add/update/delete"
        )

    if execute_state.is_column_load or execute_state.is_relationship_load:
        return

    forbidden_reason = _has_forbidden_construct(stmt, has_mappers=bool(execute_state.all_mappers))
    if forbidden_reason is not None:
        raise PermissionDeniedError(forbidden_reason)

    tables = _extract_target_tables(stmt)
    if not tables:
        raise TenantContextError("Statement target tables cannot be determined")

    ctx = get_context()
    global_ref_tables = {
        "firms",
        "custodians",
        "instruments",
        "instrument_prices",
        "benchmarks",
        "benchmark_returns",
    }
    for table in tables:
        if table.name in global_ref_tables:
            continue
        policy = MODEL_POLICIES.get(table.name)
        if policy is None:
            raise PermissionDeniedError(f"No access policy declared for table '{table.name}'")
        if ctx.firm_id is None:
            raise TenantContextError(
                "Refusing tenant-scoped statement without firm_id in ExecutionContext"
            )
        if not _role_allows(policy.read_roles, ctx):
            raise PermissionDeniedError(f"Actor lacks read permission for table '{table.name}'")

    mappers = getattr(execute_state, "all_mappers", ())
    if not mappers:
        # e.g. select(func.count()).select_from(Model) — ensure firm_id WHERE is applied
        firm_id = ctx.firm_id
        for table in tables:
            if "firm_id" in table.c:
                stmt = stmt.where(table.c.firm_id == firm_id)
    else:
        firm_id = ctx.firm_id
        stmt = stmt.options(
            with_loader_criteria(
                FirmScopedMixin,
                lambda cls: cls.firm_id == firm_id,
                include_aliases=True,
            )
        )
        for mapper in mappers:
            if issubclass(mapper.class_, FirmScopedMixin) and not ctx.is_firm_wide_compliance:
                stmt = _apply_relationship_criteria(stmt, mapper.class_, ctx)

    execute_state.statement = stmt


def _check_write_object_scope(obj: Any, ctx: ExecutionContext, *, is_dirty: bool) -> None:
    """Verify firm_id, write policy, scope immutability, and role-grant rules."""
    if not isinstance(obj, FirmScopedMixin):
        return

    if ctx.firm_id is None:
        raise TenantContextError("Refusing tenant-scoped write without firm_id in ExecutionContext")

    if ctx.is_firm_wide_compliance:
        raise PermissionDeniedError("Compliance is firm-wide read-only")

    raw: Any = obj
    table_name = getattr(obj, "__tablename__", "")
    policy = MODEL_POLICIES.get(table_name)
    if policy is None:
        raise PermissionDeniedError(f"No access policy declared for table '{table_name}'")

    if not _role_allows(policy.write_roles, ctx):
        raise PermissionDeniedError(f"Actor lacks write permission for table '{table_name}'")

    if raw.firm_id != ctx.firm_id:
        raise PermissionDeniedError("Cross-firm write denied")

    if is_dirty:
        state = inspect(obj)
        for col in policy.immutable_scope_columns:
            if col in state.attrs and state.attrs[col].history.has_changes():
                raise PermissionDeniedError(f"Scope column '{col}' is immutable after insert")

    if table_name in {"user_roles", "plan_sponsor_roles"} and raw.user_id == ctx.user_id:
        raise PermissionDeniedError("Users cannot grant or modify their own roles")

    if policy.scope_type == "household":
        target_hh = raw.id if table_name == "households" else raw.household_id
        if target_hh not in ctx.authorized_household_ids:
            raise PermissionDeniedError("Cross-household write denied")
    elif policy.scope_type == "plan":
        target_plan = raw.id if table_name == "plans" else raw.plan_id
        if target_plan not in ctx.authorized_plan_ids:
            raise PermissionDeniedError("Cross-plan write denied")
    elif policy.scope_type == "participant" and (
        raw.plan_id not in ctx.authorized_plan_ids
        and raw.id not in ctx.authorized_participant_ids
    ):
        raise PermissionDeniedError("Cross-plan/participant write denied")
    if table_name == "audit_events" and ctx.is_auth_service:
        return
    elif policy.scope_type == "multi_scope":
        hh_ok = raw.household_id is not None and raw.household_id in ctx.authorized_household_ids
        plan_ok = (
            getattr(raw, "plan_id", None) is not None
            and raw.plan_id in ctx.authorized_plan_ids
        )
        part_ok = (
            raw.participant_id is not None and raw.participant_id in ctx.authorized_participant_ids
        )
        if not (hh_ok or plan_ok or part_ok):
            raise PermissionDeniedError("Write outside authorized household/plan/participant scope")
    elif policy.scope_type == "document":
        hh_ok = raw.household_id is not None and raw.household_id in ctx.authorized_household_ids
        plan_ok = raw.plan_id is not None and raw.plan_id in ctx.authorized_plan_ids
        if not (hh_ok or plan_ok):
            raise PermissionDeniedError("Document write outside authorized household/plan scope")


@event.listens_for(Session, "before_flush")
def _enforce_write_scope(session: Session, _flush_context: Any, _instances: Any) -> None:
    """Enforce firm, policy, immutability, and relationship scope on every ORM write."""
    if is_in_preauth_lookup():
        raise PermissionDeniedError("Writes are prohibited inside pre-auth lookup scope")

    ctx = get_context()
    for obj in session.new:
        _check_write_object_scope(obj, ctx, is_dirty=False)
    for obj in (*session.dirty, *session.deleted):
        _check_write_object_scope(obj, ctx, is_dirty=True)


def create_engine_and_sessionmaker(
    database_url: str | None = None,
) -> tuple[AsyncEngine, async_sessionmaker[NexgileAsyncSession]]:
    """Create an async SQLAlchemy engine and NexgileAsyncSession factory for SQLite."""
    url = database_url or get_settings().database_url
    if url.startswith("sqlite") and ":memory:" not in url:
        db_path_str = url.split("///", 1)[-1]
        if db_path_str:
            Path(db_path_str).parent.mkdir(parents=True, exist_ok=True)

    engine = create_async_engine(url, echo=False, future=True)
    event.listen(engine.sync_engine, "connect", _enable_sqlite_pragmas)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=NexgileAsyncSession,
        expire_on_commit=True,
        autoflush=False,
    )
    return engine, session_factory


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[NexgileAsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Return the singleton async engine."""
    global _engine, _session_factory
    if _engine is None:
        _engine, _session_factory = create_engine_and_sessionmaker()
    return _engine


def get_session_factory() -> async_sessionmaker[NexgileAsyncSession]:
    """Return the singleton async session factory."""
    global _engine, _session_factory
    if _session_factory is None:
        _engine, _session_factory = create_engine_and_sessionmaker()
    return _session_factory


async def get_db_session() -> AsyncIterator[NexgileAsyncSession]:
    """FastAPI dependency yielding a NexgileAsyncSession."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def mark_interrupted_jobs(engine: AsyncEngine) -> int:
    """On API startup, mark any orphaned 'running' jobs as 'interrupted' for retry."""
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                "UPDATE background_jobs "
                "SET status = 'interrupted', "
                "error_message = 'Process restarted while job was running' "
                "WHERE status = 'running'"
            )
        )
        return int(result.rowcount or 0)
