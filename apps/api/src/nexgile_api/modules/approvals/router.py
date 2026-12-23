"""Approvals workflow API router (enforces requester != approver)."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.approvals.models import Approval, ApprovalDecision
from nexgile_api.modules.audit.service import record_audit_event

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])


class CreateApprovalRequest(BaseModel):
    workflow_type: str
    target_type: str
    target_id: UUID
    household_id: UUID | None = None
    plan_id: UUID | None = None
    participant_id: UUID | None = None
    required_steps: int = 1
    payload_snapshot: dict[str, Any] = {}


class DecisionRequest(BaseModel):
    decision: str  # approved | rejected
    reason: str | None = None


class ApprovalOut(BaseModel):
    id: UUID
    firm_id: UUID
    workflow_type: str
    target_type: str
    target_id: UUID
    household_id: UUID | None
    plan_id: UUID | None
    requester_id: UUID
    required_steps: int
    status: str
    payload_snapshot: dict[str, Any]
    created_at: datetime


@router.get("", response_model=list[ApprovalOut])
async def list_approvals(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[ApprovalOut]:
    """List approval requests within current scope."""
    _, repo = auth
    items = await repo.list(Approval)
    return [
        ApprovalOut(
            id=a.id,
            firm_id=a.firm_id,
            workflow_type=a.workflow_type,
            target_type=a.target_type,
            target_id=a.target_id,
            household_id=a.household_id,
            plan_id=a.plan_id,
            requester_id=a.requester_id,
            required_steps=a.required_steps,
            status=a.status,
            payload_snapshot=a.payload_snapshot,
            created_at=a.created_at,
        )
        for a in items
    ]


@router.post("", response_model=ApprovalOut, status_code=201)
async def create_approval(
    payload: CreateApprovalRequest,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> ApprovalOut:
    """Create a new approval request."""
    ctx, repo = auth
    assert ctx.firm_id is not None and ctx.user_id is not None

    approval = Approval(
        firm_id=ctx.firm_id,
        workflow_type=payload.workflow_type,
        target_type=payload.target_type,
        target_id=payload.target_id,
        household_id=payload.household_id,
        plan_id=payload.plan_id,
        participant_id=payload.participant_id,
        requester_id=ctx.user_id,
        required_steps=payload.required_steps,
        status="pending",
        payload_snapshot=payload.payload_snapshot,
    )
    repo.add(approval)
    await repo.flush()
    await record_audit_event(
        repo,
        action="approval.requested",
        target_type="approval",
        target_id=approval.id,
        household_id=approval.household_id,
        plan_id=approval.plan_id,
        participant_id=approval.participant_id,
        after_state={"workflow_type": approval.workflow_type, "status": "pending"},
    )
    out = ApprovalOut(
        id=approval.id,
        firm_id=approval.firm_id,
        workflow_type=approval.workflow_type,
        target_type=approval.target_type,
        target_id=approval.target_id,
        household_id=approval.household_id,
        plan_id=approval.plan_id,
        requester_id=approval.requester_id,
        required_steps=approval.required_steps,
        status=approval.status,
        payload_snapshot=approval.payload_snapshot,
        created_at=approval.created_at,
    )
    await repo.commit()
    return out


@router.post("/{approval_id}/decisions", response_model=ApprovalOut)
async def decide_approval(
    approval_id: UUID,
    payload: DecisionRequest,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> ApprovalOut:
    """Record an approval or rejection step (self-approval forbidden)."""
    ctx, repo = auth
    assert ctx.firm_id is not None and ctx.user_id is not None

    if payload.decision not in {"approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'")

    approval = await repo.get(Approval, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="Approval request not found")

    if approval.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval is already {approval.status}")

    if approval.requester_id == ctx.user_id:
        raise HTTPException(status_code=403, detail="Requester cannot approve their own request")

    existing = await repo.list(
        ApprovalDecision, filters={"approval_id": approval.id}, limit=50
    )
    next_step = len(existing) + 1
    decision = ApprovalDecision(
        firm_id=ctx.firm_id,
        approval_id=approval.id,
        step_number=next_step,
        approver_id=ctx.user_id,
        decision=payload.decision,
        reason=payload.reason,
    )
    repo.add(decision)
    await repo.flush()

    if payload.decision == "rejected":
        await repo.update(approval, status="rejected", decided_at=datetime.now(UTC))
    elif next_step >= approval.required_steps:
        await repo.update(approval, status="approved", decided_at=datetime.now(UTC))

    await record_audit_event(
        repo,
        action=f"approval.{payload.decision}",
        target_type="approval",
        target_id=approval.id,
        household_id=approval.household_id,
        plan_id=approval.plan_id,
        participant_id=approval.participant_id,
        after_state={"step": next_step, "status": approval.status},
        reason=payload.reason,
    )
    out = ApprovalOut(
        id=approval.id,
        firm_id=approval.firm_id,
        workflow_type=approval.workflow_type,
        target_type=approval.target_type,
        target_id=approval.target_id,
        household_id=approval.household_id,
        plan_id=approval.plan_id,
        requester_id=approval.requester_id,
        required_steps=approval.required_steps,
        status=approval.status,
        payload_snapshot=approval.payload_snapshot,
        created_at=approval.created_at,
    )
    await repo.commit()
    return out
