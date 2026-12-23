"""Households API router (relationship-scoped via ScopedRepository)."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.households.models import Household

router = APIRouter(prefix="/api/v1/households", tags=["households"])


class HouseholdOut(BaseModel):
    id: UUID
    firm_id: UUID
    name: str
    tier: str


@router.get("", response_model=list[HouseholdOut])
async def list_households(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[HouseholdOut]:
    """List households visible to the current user."""
    _, repo = auth
    items = await repo.list(Household)
    return [
        HouseholdOut(id=h.id, firm_id=h.firm_id, name=h.name, tier=h.tier)
        for h in items
    ]


@router.get("/{household_id}", response_model=HouseholdOut)
async def get_household(
    household_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> HouseholdOut:
    """Fetch a single household if authorized."""
    _, repo = auth
    h = await repo.get(Household, household_id)
    if h is None:
        raise HTTPException(status_code=404, detail="Household not found")
    return HouseholdOut(id=h.id, firm_id=h.firm_id, name=h.name, tier=h.tier)
