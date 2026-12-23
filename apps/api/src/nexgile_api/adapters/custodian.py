"""Custodian / aggregator adapter interface and idempotent mock implementation."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from nexgile_api.core.context import get_context
from nexgile_api.core.errors import TenantContextError
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.accounts.models import (
    Account,
    AccountBalanceSnapshot,
    ImportBatch,
    Transaction,
)


@dataclass(frozen=True)
class MockSyncResult:
    """Result summary of an idempotent custodian sync."""

    batch_id: UUID
    accounts_synced: int
    transactions_inserted: int
    duplicates_skipped: int


class CustodianAdapter(Protocol):
    """Protocol for external custodian/aggregator integrations."""

    async def sync_household(
        self,
        repo: ScopedRepository,
        *,
        household_id: UUID,
        custodian_id: UUID,
    ) -> MockSyncResult:
        """Fetch latest balances/transactions and persist idempotently."""
        ...


class MockCustodianAdapter:
    """Mock custodian adapter with idempotent duplicate-prevention checks."""

    async def sync_household(
        self,
        repo: ScopedRepository,
        *,
        household_id: UUID,
        custodian_id: UUID,
    ) -> MockSyncResult:
        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id required")

        now = datetime.now(UTC)
        batch = ImportBatch(
            firm_id=ctx.firm_id,
            provider_name="mock_custodian",
            status="completed",
            as_of_at=now,
        )
        repo.add(batch)
        await repo.flush()

        existing_accts = await repo.list(
            Account,
            filters={"household_id": household_id, "custodian_id": custodian_id},
        )
        txns_inserted = 0
        dups_skipped = 0

        for acct in existing_accts:
            sample_txn_id = f"mock-div-{acct.id.hex[:8]}-{date.today().isoformat()}"
            existing_txns = await repo.list(
                Transaction,
                filters={"account_id": acct.id, "provider_txn_id": sample_txn_id},
                limit=1,
            )
            if existing_txns:
                dups_skipped += 1
            elif acct.account_category == "asset":
                repo.add(
                    Transaction(
                        firm_id=ctx.firm_id,
                        account_id=acct.id,
                        import_batch_id=batch.id,
                        provider_txn_id=sample_txn_id,
                        txn_type="dividend",
                        quantity=Decimal("0.00000000"),
                        amount=Decimal("125.5000"),
                        currency="USD",
                        trade_date=date.today(),
                        data_source="mock_custodian",
                        as_of_at=now,
                    )
                )
                txns_inserted += 1

            today = date.today()
            existing_snap = await repo.list(
                AccountBalanceSnapshot,
                filters={"account_id": acct.id, "as_of_date": today},
                limit=1,
            )
            if not existing_snap:
                repo.add(
                    AccountBalanceSnapshot(
                        firm_id=ctx.firm_id,
                        account_id=acct.id,
                        import_batch_id=batch.id,
                        as_of_date=today,
                        market_value=acct.market_value,
                        cash_balance=Decimal("0.0000"),
                        currency="USD",
                        data_source="mock_custodian",
                        as_of_at=now,
                    )
                )

        await repo.flush()
        return MockSyncResult(
            batch_id=batch.id,
            accounts_synced=len(existing_accts),
            transactions_inserted=txns_inserted,
            duplicates_skipped=dups_skipped,
        )
