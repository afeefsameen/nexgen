"""Financial goals and what-if scenarios API router."""

from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.decimal_utils import MoneyDecimal
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.goals.models import Goal, Scenario

router = APIRouter(prefix="/api/v1/goals", tags=["goals"])


class GoalOut(BaseModel):
    id: UUID
    goal_type: str
    name: str
    target_amount: MoneyDecimal
    funded_amount: MoneyDecimal
    target_date: date
    priority: int


class CreateScenarioRequest(BaseModel):
    name: str
    assumptions: dict[str, Any]


class ScenarioOut(BaseModel):
    id: UUID
    goal_id: UUID
    name: str
    assumptions: dict[str, Any]
    method_version: str
    is_book_of_record: bool


@router.get("", response_model=list[GoalOut])
async def list_goals(
    household_id: UUID | None = None,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[GoalOut]:
    """List household goals with calculated funded amounts."""
    ctx, repo = auth
    target_hh = household_id or next(iter(ctx.authorized_household_ids), None)
    if target_hh is None:
        return []
    rows = await repo.get_goals_with_funding(household_id=target_hh)
    return [
        GoalOut(
            id=r.id,
            goal_type=r.goal_type,
            name=r.name,
            target_amount=r.target_amount,
            funded_amount=r.funded_amount,
            target_date=r.target_date,
            priority=r.priority,
        )
        for r in rows
    ]


@router.post("/{goal_id}/scenarios", response_model=ScenarioOut, status_code=201)
async def create_scenario(
    goal_id: UUID,
    payload: CreateScenarioRequest,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> ScenarioOut:
    """Save a non-book-of-record what-if scenario for a goal."""
    ctx, repo = auth
    assert ctx.firm_id is not None

    goal = await repo.get(Goal, goal_id)
    if goal is None:
        raise HTTPException(status_code=404, detail="Goal not found")

    scenario = Scenario(
        firm_id=ctx.firm_id,
        goal_id=goal.id,
        name=payload.name,
        assumptions=payload.assumptions,
        method_version="det-v1",
        is_book_of_record=False,
    )
    repo.add(scenario)
    await repo.flush()
    out = ScenarioOut(
        id=scenario.id,
        goal_id=scenario.goal_id,
        name=scenario.name,
        assumptions=scenario.assumptions,
        method_version=scenario.method_version,
        is_book_of_record=scenario.is_book_of_record,
    )
    await repo.commit()
    return out
