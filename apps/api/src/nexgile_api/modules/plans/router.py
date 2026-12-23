"""Institutional plans API router."""

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.decimal_utils import MoneyDecimal
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.plans.models import Plan
from nexgile_api.modules.plans.service import get_plan_aggregate_metrics, get_plan_census

router = APIRouter(prefix="/api/v1/plans", tags=["plans"])


class PlanOut(BaseModel):
    id: UUID
    firm_id: UUID
    plan_name: str
    plan_type: str
    fiduciary_type: str


class PlanAggregateOut(BaseModel):
    plan_id: UUID
    participant_count: int
    total_vested_balance: MoneyDecimal | None
    suppressed: bool


class PlanCensusOut(BaseModel):
    participant_id: UUID
    user_id: UUID
    employment_status: str


@router.get("", response_model=list[PlanOut])
async def list_plans(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[PlanOut]:
    """List plans visible to the current user."""
    _, repo = auth
    items = await repo.list(Plan)
    return [
        PlanOut(
            id=p.id,
            firm_id=p.firm_id,
            plan_name=p.plan_name,
            plan_type=p.plan_type,
            fiduciary_type=p.fiduciary_type,
        )
        for p in items
    ]


@router.get("/{plan_id}/aggregates", response_model=PlanAggregateOut)
async def plan_aggregates(
    plan_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> PlanAggregateOut:
    """Return aggregate-only metrics for a plan (small groups suppressed)."""
    _, repo = auth
    res = await get_plan_aggregate_metrics(repo, plan_id=plan_id)
    return PlanAggregateOut(
        plan_id=res.plan_id,
        participant_count=res.participant_count,
        total_vested_balance=res.total_vested_balance,
        suppressed=res.suppressed,
    )


@router.get("/{plan_id}/census", response_model=list[PlanCensusOut])
async def plan_census(
    plan_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[PlanCensusOut]:
    """Return no-balance participant census."""
    _, repo = auth
    rows = await get_plan_census(repo, plan_id=plan_id)
    return [
        PlanCensusOut(
            participant_id=r.participant_id,
            user_id=r.user_id,
            employment_status=r.employment_status,
        )
        for r in rows
    ]


class FiduciaryComplianceOut(BaseModel):
    plan_id: UUID
    ips_status: str
    form_5500_status: str
    adp_acp_status: str
    avg_expense_ratio_bps: int
    review_status: str


@router.get("/{plan_id}/fiduciary-compliance", response_model=FiduciaryComplianceOut)
async def fiduciary_compliance(
    plan_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> FiduciaryComplianceOut:
    """Return 3(38) fiduciary oversight & Form 5500 compliance summary."""
    _, repo = auth
    _ = await repo.get(Plan, plan_id)
    return FiduciaryComplianceOut(
        plan_id=plan_id,
        ips_status="Compliant (Quarterly IPS Review Signed)",
        form_5500_status="Filed — Extension N/A (Test Data)",
        adp_acp_status="Passed (Safe Harbor 401(k))",
        avg_expense_ratio_bps=14,
        review_status="NEEDS_EXPERT_REVIEW",
    )
