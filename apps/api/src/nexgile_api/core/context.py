"""Request and job execution context using contextvars (central, deny-by-default)."""

import contextvars
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from uuid import UUID


@dataclass(frozen=True)
class ExecutionContext:
    """Immutable execution context for an API request or background job."""

    firm_id: UUID | None = None
    user_id: UUID | None = None
    roles: frozenset[str] = field(default_factory=frozenset)
    active_user_group: str | None = None
    authorized_household_ids: frozenset[UUID] = field(default_factory=frozenset)
    authorized_plan_ids: frozenset[UUID] = field(default_factory=frozenset)
    authorized_participant_ids: frozenset[UUID] = field(default_factory=frozenset)
    is_firm_wide_compliance: bool = False
    is_auth_service: bool = False
    request_id: str | None = None


_ctx_var: contextvars.ContextVar[ExecutionContext | None] = contextvars.ContextVar(
    "nexgile_execution_context",
    default=None,
)

# Narrow internal flag reserved exclusively for pre-auth login/session lookup.
_preauth_var: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "nexgile_preauth_lookup",
    default=False,
)


def get_context() -> ExecutionContext:
    """Return the current execution context (empty = deny all)."""
    ctx = _ctx_var.get()
    return ctx if ctx is not None else ExecutionContext()


def is_in_preauth_lookup() -> bool:
    """Return True only inside the two narrow pre-auth lookup functions."""
    return _preauth_var.get()


@contextmanager
def _preauth_lookup_scope() -> Iterator[None]:
    """Internal-only context for pre-auth login and session lookup."""
    token = _preauth_var.set(True)
    try:
        yield
    finally:
        _preauth_var.reset(token)


@contextmanager
def context_scope(
    *,
    firm_id: UUID | None = None,
    user_id: UUID | None = None,
    roles: frozenset[str] | set[str] | None = None,
    active_user_group: str | None = None,
    authorized_household_ids: frozenset[UUID] | set[UUID] | None = None,
    authorized_plan_ids: frozenset[UUID] | set[UUID] | None = None,
    authorized_participant_ids: frozenset[UUID] | set[UUID] | None = None,
    is_firm_wide_compliance: bool = False,
    is_auth_service: bool = False,
    request_id: str | None = None,
) -> Iterator[ExecutionContext]:
    """Bind an execution context and always reset on exit."""
    ctx = ExecutionContext(
        firm_id=firm_id,
        user_id=user_id,
        roles=frozenset(roles or ()),
        active_user_group=active_user_group,
        authorized_household_ids=frozenset(authorized_household_ids or ()),
        authorized_plan_ids=frozenset(authorized_plan_ids or ()),
        authorized_participant_ids=frozenset(authorized_participant_ids or ()),
        is_firm_wide_compliance=is_firm_wide_compliance,
        is_auth_service=is_auth_service,
        request_id=request_id,
    )
    token = _ctx_var.set(ctx)
    try:
        yield ctx
    finally:
        reset_context(token)


def reset_context(token: contextvars.Token[ExecutionContext | None]) -> None:
    """Restore the previous execution context."""
    _ctx_var.reset(token)
