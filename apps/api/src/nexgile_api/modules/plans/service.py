"""Narrowly scoped plan queries: aggregate-only, no-balance census, and aggregation check."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, select

from nexgile_api.core.context import get_context
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.households.models import HouseholdMembership
from nexgile_api.modules.plans.models import Participant, PlanSponsorRole

# NEEDS_EXPERT_REVIEW: minimum group size before returning aggregate metrics
MIN_AGGREGATE_GROUP_SIZE = 5


@dataclass(frozen=True)
class PlanAggregateMetrics:
    """Aggregate-only plan metrics (no individual PII or balances)."""

    plan_id: UUID
    participant_count: int
    total_vested_balance: Decimal | None
    suppressed: bool


@dataclass(frozen=True)
class ParticipantCensusRow:
    """No-balance participant census projection for HR read-only roles."""

    participant_id: UUID
    user_id: UUID
    employment_status: str


async def get_plan_aggregate_metrics(
    repo: ScopedRepository,
    *,
    plan_id: UUID,
) -> PlanAggregateMetrics:
    """Return aggregate-only metrics for a plan, suppressing small groups."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("firm_id and user_id context required")

    # Explicit firm + plan sponsor/advisor check
    sponsor_stmt = select(PlanSponsorRole).where(
        PlanSponsorRole.firm_id == ctx.firm_id,
        PlanSponsorRole.plan_id == plan_id,
        PlanSponsorRole.user_id == ctx.user_id,
    )
    sponsor_role = (await repo.execute(sponsor_stmt)).scalar_one_or_none()
    if sponsor_role is None and "compliance_officer" not in ctx.roles:
        raise PermissionDeniedError("Not authorized to view plan aggregate metrics")

    agg_stmt = select(
        func.count(Participant.id),
        func.coalesce(func.sum(Participant.vested_balance), Decimal("0.0000")),
    ).where(
        Participant.firm_id == ctx.firm_id,
        Participant.plan_id == plan_id,
    )
    agg_row: Any = (await repo.execute(agg_stmt)).one()
    count_val, total_val = agg_row
    participant_count = int(count_val or 0)

    if participant_count < MIN_AGGREGATE_GROUP_SIZE:
        return PlanAggregateMetrics(
            plan_id=plan_id,
            participant_count=participant_count,
            total_vested_balance=None,
            suppressed=True,
        )

    return PlanAggregateMetrics(
        plan_id=plan_id,
        participant_count=participant_count,
        total_vested_balance=Decimal(str(total_val)),
        suppressed=False,
    )


async def get_plan_census(
    repo: ScopedRepository,
    *,
    plan_id: UUID,
) -> list[ParticipantCensusRow]:
    """Return no-balance census rows (never selects vested_balance)."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("firm_id and user_id context required")

    sponsor_stmt = select(PlanSponsorRole).where(
        PlanSponsorRole.firm_id == ctx.firm_id,
        PlanSponsorRole.plan_id == plan_id,
        PlanSponsorRole.user_id == ctx.user_id,
    )
    sponsor_role = (await repo.execute(sponsor_stmt)).scalar_one_or_none()
    if sponsor_role is None:
        raise PermissionDeniedError("Not authorized to view plan census")

    census_stmt = select(
        Participant.id,
        Participant.user_id,
        Participant.employment_status,
    ).where(
        Participant.firm_id == ctx.firm_id,
        Participant.plan_id == plan_id,
    )
    rows: Sequence[Any] = (await repo.execute(census_stmt)).all()
    return [
        ParticipantCensusRow(
            participant_id=row[0],
            user_id=row[1],
            employment_status=row[2],
        )
        for row in rows
    ]


async def get_household_aggregatable_participants(
    repo: ScopedRepository,
    *,
    household_id: UUID,
) -> list[Participant]:
    """Return only participant records opted into household aggregation."""
    ctx = get_context()
    if ctx.firm_id is None:
        raise TenantContextError("firm_id context required")

    stmt = (
        select(Participant)
        .join(
            HouseholdMembership,
            (HouseholdMembership.user_id == Participant.user_id)
            & (HouseholdMembership.firm_id == Participant.firm_id),
        )
        .where(
            Participant.firm_id == ctx.firm_id,
            HouseholdMembership.household_id == household_id,
            HouseholdMembership.relationship_role.in_(("primary", "spouse")),
            Participant.allow_household_aggregation.is_(True),
        )
    )
    return list((await repo.execute(stmt)).scalars().all())
