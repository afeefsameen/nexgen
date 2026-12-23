"""Portfolio, benchmark, and return history ORM models."""

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


class Benchmark(Base):
    """Global market benchmark."""

    __tablename__ = "benchmarks"
    __table_args__ = (CheckConstraint("currency = 'USD'", name="ck_benchmarks_currency_usd"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")


class BenchmarkReturn(Base):
    """Historical benchmark return series."""

    __tablename__ = "benchmark_returns"
    __table_args__ = (
        UniqueConstraint("benchmark_id", "return_date", "data_source", name="uq_bench_ret"),
        CheckConstraint("currency = 'USD'", name="ck_bench_ret_currency_usd"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    benchmark_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("benchmarks.id", ondelete="CASCADE"), nullable=False
    )
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    daily_return: Mapped[Decimal] = mapped_column(Numeric(12, 8), nullable=False)
    cumulative_index: Mapped[Decimal] = mapped_column(Numeric(19, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="mock_market")


class Portfolio(FirmScopedMixin, Base):
    """Household portfolio grouping accounts against a benchmark."""

    __tablename__ = "portfolios"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_portfolios_firm_id_id"),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="CASCADE",
            name="fk_portfolios_household",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    household_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    benchmark_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("benchmarks.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class PortfolioAccount(FirmScopedMixin, Base):
    """Links accounts into a portfolio."""

    __tablename__ = "portfolio_accounts"
    __table_args__ = (
        UniqueConstraint("firm_id", "portfolio_id", "account_id", name="uq_portfolio_acct"),
        ForeignKeyConstraint(
            ["firm_id", "portfolio_id"],
            ["portfolios.firm_id", "portfolios.id"],
            ondelete="CASCADE",
            name="fk_pa_portfolio",
        ),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_pa_account",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    portfolio_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
