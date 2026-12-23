"""Plans service delegating to ScopedRepository named queries."""

from uuid import UUID

from nexgile_api.core.repository import (
    PlanAggregateResult,
    PlanCensusRow,
    ScopedRepository,
)
from nexgile_api.modules.plans.models import Participant


async def get_plan_aggregate_metrics(
    repo: ScopedRepository,
    *,
    plan_id: UUID,
) -> PlanAggregateResult:
    """Return aggregate-only metrics for a plan, suppressing small groups."""
    return await repo.get_plan_aggregate_metrics(plan_id=plan_id)


async def get_plan_census(
    repo: ScopedRepository,
    *,
    plan_id: UUID,
) -> list[PlanCensusRow]:
    """Return no-balance census rows."""
    return await repo.get_plan_census(plan_id=plan_id)


async def get_household_aggregatable_participants(
    repo: ScopedRepository,
    *,
    household_id: UUID,
) -> list[Participant]:
    """Return only participant records opted into household aggregation."""
    return await repo.get_household_aggregatable_participants(household_id=household_id)
