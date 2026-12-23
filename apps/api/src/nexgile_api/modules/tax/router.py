"""Tax-loss harvesting, estate, and philanthropy summary router."""

from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.decimal_utils import MoneyDecimal
from nexgile_api.core.repository import ScopedRepository

router = APIRouter(prefix="/api/v1/tax", tags=["tax"])


class TaxOpportunityOut(BaseModel):
    symbol: str
    unrealized_loss: MoneyDecimal
    replacement_symbol: str
    wash_sale_clear: bool
    review_status: str


class TaxEstateSummaryOut(BaseModel):
    tlh_opportunities: list[TaxOpportunityOut]
    estimated_rmd: MoneyDecimal
    estate_plan_status: str
    daf_balance: MoneyDecimal
    review_status: str


@router.get("/summary", response_model=TaxEstateSummaryOut)
async def tax_estate_summary(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> TaxEstateSummaryOut:
    """Return TLH opportunities, RMD estimate, estate & DAF summary (test data)."""
    _ = auth
    return TaxEstateSummaryOut(
        tlh_opportunities=[
            TaxOpportunityOut(
                symbol="BND",
                unrealized_loss=Decimal("-10000.0000"),
                replacement_symbol="AGG",
                wash_sale_clear=True,
                review_status="NEEDS_EXPERT_REVIEW",
            )
        ],
        estimated_rmd=Decimal("0.0000"),
        estate_plan_status="Revocable Living Trust & Pour-Over Will on file (Review Due 2027)",
        daf_balance=Decimal("85000.0000"),
        review_status="NEEDS_EXPERT_REVIEW",
    )
