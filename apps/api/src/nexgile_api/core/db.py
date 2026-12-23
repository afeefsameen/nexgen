"""Async SQLite database engine, session factory, and central deny-by-default scoping."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Delete,
    Insert,
    Select,
    Table,
    TextClause,
    Update,
    Uuid,
    event,
    inspect,
    or_,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, with_loader_criteria
from sqlalchemy.sql import visitors

from nexgile_api.core.config import get_settings
from nexgile_api.core.context import ExecutionContext, get_context, is_in_preauth_lookup
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError
from nexgile_api.core.policies import MODEL_POLICIES, ModelPolicy


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


class FirmScopedMixin:
    """Mixin for all tenant-owned tables carrying firm_id."""

    firm_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)


class NexgileAsyncSession(AsyncSession):
    """AsyncSession subclass that blocks direct raw connection() access."""

    async def connection(self, **kw: Any) -> Any:  # type: ignore[override]
        raise TenantContextError(
            "Direct session.connection() is prohibited; use ScopedRepository"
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
    """Extract all SQLAlchemy Table nodes referenced by a statement."""
    tables: set[Table] = set()
    for node in visitors.iterate(statement):
        if isinstance(node, Table):
            tables.add(node)
    return tables


def _is_raw_table_select(statement: Any) -> bool:
    """Detect raw Table selects like select(Model.__table__) without ORM entity."""
    if not isinstance(statement, Select):
        return False
    raw_cols = getattr(statement, "_raw_columns", ())
    return any(isinstance(col, Table) for col in raw_cols)


def _apply_table_scope_criteria(
    statement: Any,
    table: Table,
    policy: ModelPolicy,
    ctx: ExecutionContext,
) -> Any:
    """Apply firm_id and relationship WHERE criteria directly to a Select/Update/Delete."""
    firm_id = ctx.firm_id
    if "firm_id" in table.c:
        statement = statement.where(table.c.firm_id == firm_id)

    if ctx.is_firm_wide_compliance:
        return statement

    hh_ids = tuple(ctx.authorized_household_ids)
    plan_ids = tuple(ctx.authorized_plan_ids)
    part_ids = tuple(ctx.authorized_participant_ids)

    if policy.scope_type == "household":
        col = table.c.id if table.name == "households" else table.c.household_id
        statement = statement.where(col.in_(hh_ids))
    elif policy.scope_type == "plan":
        col = table.c.id if table.name == "plans" else table.c.plan_id
        statement = statement.where(col.in_(plan_ids))
    elif policy.scope_type == "participant":
        statement = statement.where(
            or_(table.c.plan_id.in_(plan_ids), table.c.id.in_(part_ids))
        )
    elif policy.scope_type == "multi_scope":
        statement = statement.where(
            or_(
                table.c.household_id.in_(hh_ids),
                table.c.plan_id.in_(plan_ids),
                table.c.participant_id.in_(part_ids),
            )
        )
    elif policy.scope_type == "document":
        statement = statement.where(
            or_(table.c.household_id.in_(hh_ids), table.c.plan_id.in_(plan_ids))
        )
    return statement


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
                lambda c: or_(c.household_id.in_(hh_ids), c.plan_id.in_(plan_ids)),
                include_aliases=True,
            )
        )
    return statement


@event.listens_for(Session, "do_orm_execute")
def _enforce_tenant_and_relationship_scope(execute_state: Any) -> None:
    """Central deny-by-default filter for all ORM and Core statements."""
    stmt = execute_state.statement

    if is_in_preauth_lookup():
        if not isinstance(stmt, Select):
            raise PermissionDeniedError("Only SELECT is permitted in pre-auth lookup")
        return

    if isinstance(stmt, TextClause):
        raise TenantContextError(
            "Raw SQL is prohibited in tenant-scoped sessions; use ScopedRepository"
        )

    if execute_state.is_column_load or execute_state.is_relationship_load:
        return

    if not execute_state.all_mappers and _is_raw_table_select(stmt):
        raise PermissionDeniedError("Table-level select is prohibited; use ORM model queries")

    tables = _extract_target_tables(stmt)
    if not tables:
        raise TenantContextError("Statement target tables cannot be determined")

    ctx = get_context()
    is_write = isinstance(stmt, (Insert, Update, Delete))

    if is_write and ctx.is_firm_wide_compliance:
        raise PermissionDeniedError("Compliance is firm-wide read-only")

    for table in tables:
        if table.name == "firms":
            if is_write:
                raise PermissionDeniedError("Direct writes to firms table are prohibited")
            continue

        policy = MODEL_POLICIES.get(table.name)
        if policy is None:
            raise PermissionDeniedError(f"No access policy declared for table '{table.name}'")

        if ctx.firm_id is None:
            raise TenantContextError(
                "Refusing tenant-scoped statement without firm_id in ExecutionContext"
            )

        if is_write:
            if not _role_allows(policy.write_roles, ctx):
                raise PermissionDeniedError(
                    f"Actor lacks write permission for table '{table.name}'"
                )
            if isinstance(stmt, Insert):
                raise PermissionDeniedError(
                    "Core insert() is prohibited; use ScopedRepository.add()"
                )
            if isinstance(stmt, Update):
                raw_vals = getattr(stmt, "_values", None) or {}
                for col_key in raw_vals:
                    col_name = col_key.name if hasattr(col_key, "name") else str(col_key)
                    if col_name in policy.immutable_scope_columns:
                        raise PermissionDeniedError(
                            f"Scope column '{col_name}' is immutable after insert"
                        )
        else:
            if not _role_allows(policy.read_roles, ctx):
                raise PermissionDeniedError(
                    f"Actor lacks read permission for table '{table.name}'"
                )

        if isinstance(stmt, (Select, Update, Delete)):
            stmt = _apply_table_scope_criteria(stmt, table, policy, ctx)

    mappers = getattr(execute_state, "all_mappers", ())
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

    # Users can never grant or modify their own roles or sponsor grants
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
    elif policy.scope_type == "participant":
        if (
            raw.plan_id not in ctx.authorized_plan_ids
            and raw.id not in ctx.authorized_participant_ids
        ):
            raise PermissionDeniedError("Cross-plan/participant write denied")
    elif policy.scope_type == "multi_scope":
        hh_ok = raw.household_id is not None and raw.household_id in ctx.authorized_household_ids
        plan_ok = raw.plan_id is not None and raw.plan_id in ctx.authorized_plan_ids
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
