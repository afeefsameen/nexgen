"""Portfolio, net-worth timeline, and mock custodian sync router."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nexgile_api.adapters.custodian import MockCustodianAdapter
from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.decimal_utils import MoneyDecimal
from nexgile_api.core.repository import ScopedRepository

router = APIRouter(prefix="/api/v1/portfolios", tags=["portfolios"])
custodian_adapter = MockCustodianAdapter()


class NetWorthPointOut(BaseModel):
    as_of_date: date
    assets_total: MoneyDecimal
    liabilities_total: MoneyDecimal
    net_worth: MoneyDecimal


class MockSyncOut(BaseModel):
    batch_id: UUID
    accounts_synced: int
    transactions_inserted: int
    duplicates_skipped: int


@router.get("/net-worth-timeline", response_model=list[NetWorthPointOut])
async def net_worth_timeline(
    household_id: UUID | None = None,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[NetWorthPointOut]:
    """Return historical net-worth timeline for the requested or primary household."""
    ctx, repo = auth
    target_hh = household_id or next(iter(ctx.authorized_household_ids), None)
    if target_hh is None:
        return []
    points = await repo.get_net_worth_timeline(household_id=target_hh)
    return [
        NetWorthPointOut(
            as_of_date=p.as_of_date,
            assets_total=p.assets_total,
            liabilities_total=p.liabilities_total,
            net_worth=p.net_worth,
        )
        for p in points
    ]


@router.post("/mock-sync", response_model=MockSyncOut)
async def run_mock_custodian_sync(
    household_id: UUID,
    custodian_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> MockSyncOut:
    """Trigger idempotent mock custodian aggregation for a household."""
    ctx, repo = auth
    if household_id not in ctx.authorized_household_ids:
        raise HTTPException(status_code=403, detail="Not authorized for household")
    res = await custodian_adapter.sync_household(
        repo, household_id=household_id, custodian_id=custodian_id
    )
    await repo.commit()
    return MockSyncOut(
        batch_id=res.batch_id,
        accounts_synced=res.accounts_synced,
        transactions_inserted=res.transactions_inserted,
        duplicates_skipped=res.duplicates_skipped,
    )
