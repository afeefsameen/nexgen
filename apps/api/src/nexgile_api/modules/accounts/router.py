"""Accounts, holdings, tax lots, and transactions API router."""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.decimal_utils import MoneyDecimal, UnitsDecimal
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.accounts.models import Account, Transaction

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])


class AccountOut(BaseModel):
    id: UUID
    name: str
    account_mask: str
    account_type: str
    account_category: str
    market_value: MoneyDecimal
    currency: str
    data_source: str
    provider_status: str
    as_of_at: datetime


class HoldingOut(BaseModel):
    id: UUID
    account_id: UUID
    symbol: str
    instrument_name: str
    asset_class: str
    quantity: UnitsDecimal
    market_price: MoneyDecimal
    market_value: MoneyDecimal
    cost_basis_total: MoneyDecimal
    unrealized_gain: MoneyDecimal
    as_of_at: datetime


class TaxLotOut(BaseModel):
    id: UUID
    holding_id: UUID
    quantity: UnitsDecimal
    cost_basis_per_unit: MoneyDecimal
    acquired_date: date
    term: str
    as_of_at: datetime


class TransactionOut(BaseModel):
    id: UUID
    account_id: UUID
    txn_type: str
    quantity: UnitsDecimal
    amount: MoneyDecimal
    trade_date: date
    data_source: str


@router.get("", response_model=list[AccountOut])
async def list_accounts(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[AccountOut]:
    """List accounts within current scope."""
    _, repo = auth
    items = await repo.list(Account)
    return [
        AccountOut(
            id=a.id,
            name=a.name,
            account_mask=a.account_mask,
            account_type=a.account_type,
            account_category=a.account_category,
            market_value=a.market_value,
            currency=a.currency,
            data_source=a.data_source,
            provider_status=a.provider_status,
            as_of_at=a.as_of_at,
        )
        for a in items
    ]


@router.get("/{account_id}/holdings", response_model=list[HoldingOut])
async def list_account_holdings(
    account_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[HoldingOut]:
    """List holdings with instrument metadata for an authorized account."""
    _, repo = auth
    rows = await repo.get_account_holdings_with_instruments(account_id=account_id)
    return [
        HoldingOut(
            id=r.id,
            account_id=r.account_id,
            symbol=r.symbol,
            instrument_name=r.instrument_name,
            asset_class=r.asset_class,
            quantity=r.quantity,
            market_price=r.market_price,
            market_value=r.market_value,
            cost_basis_total=r.cost_basis_total,
            unrealized_gain=r.unrealized_gain,
            as_of_at=r.as_of_at,
        )
        for r in rows
    ]


@router.get("/holdings/{holding_id}/tax-lots", response_model=list[TaxLotOut])
async def list_holding_tax_lots(
    holding_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[TaxLotOut]:
    """Drill down into tax lots for an authorized holding."""
    _, repo = auth
    lots = await repo.get_holding_tax_lots(holding_id=holding_id)
    return [
        TaxLotOut(
            id=lot.id,
            holding_id=lot.holding_id,
            quantity=lot.quantity,
            cost_basis_per_unit=lot.cost_basis_per_unit,
            acquired_date=lot.acquired_date,
            term=lot.term,
            as_of_at=lot.as_of_at,
        )
        for lot in lots
    ]


@router.get("/{account_id}/transactions", response_model=list[TransactionOut])
async def list_account_transactions(
    account_id: UUID,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[TransactionOut]:
    """List transactions for an authorized account."""
    _, repo = auth
    acct = await repo.get(Account, account_id)
    if acct is None:
        raise HTTPException(status_code=404, detail="Account not found")
    txns = await repo.list(Transaction, filters={"account_id": account_id}, limit=100)
    return [
        TransactionOut(
            id=t.id,
            account_id=t.account_id,
            txn_type=t.txn_type,
            quantity=t.quantity,
            amount=t.amount,
            trade_date=t.trade_date,
            data_source=t.data_source,
        )
        for t in txns
    ]
