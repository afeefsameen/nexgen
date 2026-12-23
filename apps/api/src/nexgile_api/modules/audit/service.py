"""Append-only audit logging service."""

from typing import Any
from uuid import UUID

from nexgile_api.core.context import get_context
from nexgile_api.core.errors import TenantContextError
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.audit.models import AuditEvent


async def record_audit_event(
    repo: ScopedRepository,
    *,
    action: str,
    target_type: str,
    target_id: UUID,
    actor_role: str = "system",
    household_id: UUID | None = None,
    plan_id: UUID | None = None,
    participant_id: UUID | None = None,
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
    reason: str | None = None,
) -> AuditEvent:
    """Append an immutable audit event in the current firm/user context."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("Audit events require firm_id and user_id in ExecutionContext")

    event = AuditEvent(
        firm_id=ctx.firm_id,
        actor_id=ctx.user_id,
        actor_role=actor_role,
        action=action,
        target_type=target_type,
        target_id=target_id,
        household_id=household_id,
        plan_id=plan_id,
        participant_id=participant_id,
        before_state=before_state,
        after_state=after_state,
        reason=reason,
        request_id=ctx.request_id,
    )
    repo.add(event)
    await repo.flush()
    return event
