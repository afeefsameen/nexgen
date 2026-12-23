"""Audit log read-only API router."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.audit.models import AuditEvent

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


class AuditEventOut(BaseModel):
    id: UUID
    actor_id: UUID
    actor_role: str
    action: str
    target_type: str
    target_id: UUID
    after_state: dict[str, Any] | None
    reason: str | None
    created_at: datetime


@router.get("/events", response_model=list[AuditEventOut])
async def list_audit_events(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[AuditEventOut]:
    """List append-only audit events within current scope."""
    _, repo = auth
    events = await repo.list(AuditEvent, limit=100)
    return [
        AuditEventOut(
            id=e.id,
            actor_id=e.actor_id,
            actor_role=e.actor_role,
            action=e.action,
            target_type=e.target_type,
            target_id=e.target_id,
            after_state=e.after_state,
            reason=e.reason,
            created_at=e.created_at,
        )
        for e in events
    ]
