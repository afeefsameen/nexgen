"""Accounts, custodians, instruments, holdings, tax lots, and transactions ORM models."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Custodian(Base):
    """Global custodian/aggregator reference table."""

    __tablename__ = "custodians"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    adapter_type: Mapped[str] = mapped_column(String(64), nullable=False, default="mock")


class Instrument(Base):
    """Global security/instrument master table."""

    __tablename__ = "instruments"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    cusip: Mapped[str | None] = mapped_column(String(16), nullable=True)
    isin: Mapped[str | None] = mapped_column(String(16), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_class: Mapped[str] = mapped_column(String(64), nullable=False)
    sector: Mapped[str | None] = mapped_column(String(64), nullable=True)
    geography: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")

    __table_args__ = (CheckConstraint("currency = 'USD'", name="ck_instruments_currency_usd"),)


class InstrumentPrice(Base):
    """Historical daily price series for an instrument."""

    __tablename__ = "instrument_prices"
    __table_args__ = (
        UniqueConstraint("instrument_id", "price_date", "data_source", name="uq_instr_price"),
        CheckConstraint("currency = 'USD'", name="ck_instr_prices_currency_usd"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    price_date: Mapped[date] = mapped_column(Date, nullable=False)
    close_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_market")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ImportBatch(FirmScopedMixin, Base):
    """Data lineage batch for provider imports."""

    __tablename__ = "import_batches"
    __table_args__ = (UniqueConstraint("firm_id", "id", name="uq_import_batches_firm_id_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class CorrectionHistory(FirmScopedMixin, Base):
    """Traceable field-level correction log."""

    __tablename__ = "correction_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["firm_id", "import_batch_id"],
            ["import_batches.firm_id", "import_batches.id"],
            ondelete="SET NULL",
            name="fk_corr_batch",
        ),
        ForeignKeyConstraint(
            ["firm_id", "corrected_by"],
            ["users.firm_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_corr_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    old_value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    new_value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    corrected_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    corrected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class Account(FirmScopedMixin, Base):
    """Financial account (household-owned OR participant+plan-owned)."""

    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_accounts_firm_id_id"),
        Index(
            "uq_accounts_provider_id",
            "firm_id",
            "custodian_id",
            "provider_account_id",
            unique=True,
            sqlite_where=text("provider_account_id IS NOT NULL"),
        ),
        CheckConstraint("currency = 'USD'", name="ck_accounts_currency_usd"),
        CheckConstraint(
            "(household_id IS NOT NULL AND participant_id IS NULL AND plan_id IS NULL) OR "
            "(household_id IS NULL AND participant_id IS NOT NULL AND plan_id IS NOT NULL)",
            name="ck_accounts_owner_exclusivity",
        ),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="CASCADE",
            name="fk_accounts_household",
        ),
        ForeignKeyConstraint(
            ["firm_id", "participant_id", "plan_id"],
            ["participants.firm_id", "participants.id", "participants.plan_id"],
            ondelete="CASCADE",
            name="fk_accounts_participant_plan",
        ),
        ForeignKeyConstraint(
            ["firm_id", "import_batch_id"],
            ["import_batches.firm_id", "import_batches.id"],
            ondelete="SET NULL",
            name="fk_accounts_batch",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    household_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    participant_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    plan_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    custodian_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("custodians.id", ondelete="RESTRICT"), nullable=False
    )
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    provider_account_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    account_number_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    account_mask: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)
    account_category: Mapped[str] = mapped_column(String(16), nullable=False)
    market_value: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_custodian")
    provider_status: Mapped[str] = mapped_column(String(32), nullable=False, default="current")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class AccountBalanceSnapshot(FirmScopedMixin, Base):
    """Historical daily account balance snapshot for the Net-Worth Timeline."""

    __tablename__ = "account_balance_snapshots"
    __table_args__ = (
        UniqueConstraint("firm_id", "account_id", "as_of_date", name="uq_acct_bal_snap"),
        CheckConstraint("currency = 'USD'", name="ck_acct_snap_currency_usd"),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_acct_snap_account",
        ),
        ForeignKeyConstraint(
            ["firm_id", "import_batch_id"],
            ["import_batches.firm_id", "import_batches.id"],
            ondelete="SET NULL",
            name="fk_acct_snap_batch",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    market_value: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    cash_balance: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), nullable=False, default=Decimal("0.0000")
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_custodian")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class AccountAccessGrant(FirmScopedMixin, Base):
    """Explicit per-account access grant for family/beneficiaries."""

    __tablename__ = "account_access_grants"
    __table_args__ = (
        UniqueConstraint("firm_id", "account_id", "user_id", name="uq_acct_grant"),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_grant_account",
        ),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_grant_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    access_level: Mapped[str] = mapped_column(String(32), nullable=False, default="read")


class Holding(FirmScopedMixin, Base):
    """Current security position in an account."""

    __tablename__ = "holdings"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_holdings_firm_id_id"),
        CheckConstraint("currency = 'USD'", name="ck_holdings_currency_usd"),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_holdings_account",
        ),
        ForeignKeyConstraint(
            ["firm_id", "import_batch_id"],
            ["import_batches.firm_id", "import_batches.id"],
            ondelete="SET NULL",
            name="fk_holdings_batch",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    market_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    market_value: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    cost_basis_total: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_custodian")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class HoldingSnapshot(FirmScopedMixin, Base):
    """Historical holding snapshot for as-of allocation drill-down."""

    __tablename__ = "holding_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "firm_id", "account_id", "instrument_id", "as_of_date", name="uq_hold_snap"
        ),
        CheckConstraint("currency = 'USD'", name="ck_hold_snap_currency_usd"),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_hold_snap_account",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    instrument_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False
    )
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    market_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    market_value: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    cost_basis_total: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")


class TaxLot(FirmScopedMixin, Base):
    """Individual tax lot belonging to a holding."""

    __tablename__ = "tax_lots"
    __table_args__ = (
        CheckConstraint("currency = 'USD'", name="ck_tax_lots_currency_usd"),
        ForeignKeyConstraint(
            ["firm_id", "holding_id"],
            ["holdings.firm_id", "holdings.id"],
            ondelete="CASCADE",
            name="fk_tax_lots_holding",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    holding_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 8), nullable=False)
    cost_basis_per_unit: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    acquired_date: Mapped[date] = mapped_column(Date, nullable=False)
    term: Mapped[str] = mapped_column(String(16), nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_custodian")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class Transaction(FirmScopedMixin, Base):
    """Account transaction with duplicate-prevention provider_txn_id."""

    __tablename__ = "transactions"
    __table_args__ = (
        Index(
            "uq_transactions_provider_id",
            "firm_id",
            "account_id",
            "provider_txn_id",
            unique=True,
            sqlite_where=text("provider_txn_id IS NOT NULL"),
        ),
        CheckConstraint("currency = 'USD'", name="ck_txns_currency_usd"),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_txns_account",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    instrument_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=True
    )
    import_batch_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    provider_txn_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    txn_type: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(24, 8), nullable=False, default=Decimal("0.00000000")
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_custodian")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
