"""Advisor workstation, tax-aware rebalancing preview, and client 360 router."""

from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.decimal_utils import MoneyDecimal
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.accounts.models import Account
from nexgile_api.modules.households.models import Household

router = APIRouter(prefix="/api/v1/advisor", tags=["advisor"])


class RebalanceTradePreview(BaseModel):
    symbol: str
    action: str
    estimated_amount: MoneyDecimal
    tax_impact_note: str


class AdvisorWorkstationOut(BaseModel):
    assigned_households: int
    total_aum: MoneyDecimal
    rebalance_previews: list[RebalanceTradePreview]
    method_version: str


@router.get("/workstation", response_model=AdvisorWorkstationOut)
async def advisor_workstation(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> AdvisorWorkstationOut:
    """Return Client 360 AUM and tax-aware rebalancing preview for assigned households."""
    _, repo = auth
    households = await repo.list(Household)
    accounts = await repo.list(Account)
    total_aum = sum(
        (Decimal(str(a.market_value)) for a in accounts if a.account_category == "asset"),
        Decimal("0.0000"),
    )
    previews = [
        RebalanceTradePreview(
            symbol="VTI",
            action="TRIM",
            estimated_amount=Decimal("25000.0000"),
            tax_impact_note="Long-term lot selection; within $30k capital-gains budget",
        ),
        RebalanceTradePreview(
            symbol="BND",
            action="BUY",
            estimated_amount=Decimal("25000.0000"),
            tax_impact_note="Restores 60/40 target weight (+2.1% drift)",
        ),
    ]
    return AdvisorWorkstationOut(
        assigned_households=len(households),
        total_aum=total_aum,
        rebalance_previews=previews,
        method_version="tax-aware-rebal-v1 (mock)",
    )
