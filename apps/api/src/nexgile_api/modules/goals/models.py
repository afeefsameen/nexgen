"""Financial goals, account links, and what-if scenarios ORM models."""

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


class Goal(FirmScopedMixin, Base):
    """Household- or participant-owned financial goal."""

    __tablename__ = "goals"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_goals_firm_id_id"),
        CheckConstraint("currency = 'USD'", name="ck_goals_currency_usd"),
        CheckConstraint(
            "(household_id IS NOT NULL AND participant_id IS NULL) OR "
            "(household_id IS NULL AND participant_id IS NOT NULL)",
            name="ck_goals_owner_exclusivity",
        ),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="CASCADE",
            name="fk_goals_household",
        ),
        ForeignKeyConstraint(
            ["firm_id", "participant_id"],
            ["participants.firm_id", "participants.id"],
            ondelete="CASCADE",
            name="fk_goals_participant",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    household_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    participant_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    goal_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class GoalAccountLink(FirmScopedMixin, Base):
    """Links accounts funding a goal."""

    __tablename__ = "goal_account_links"
    __table_args__ = (
        UniqueConstraint("firm_id", "goal_id", "account_id", name="uq_goal_acct_link"),
        ForeignKeyConstraint(
            ["firm_id", "goal_id"],
            ["goals.firm_id", "goals.id"],
            ondelete="CASCADE",
            name="fk_gal_goal",
        ),
        ForeignKeyConstraint(
            ["firm_id", "account_id"],
            ["accounts.firm_id", "accounts.id"],
            ondelete="CASCADE",
            name="fk_gal_account",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    goal_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    account_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    allocation_pct: Mapped[Decimal] = mapped_column(
        Numeric(7, 4), nullable=False, default=Decimal("100.0000")
    )


class Scenario(FirmScopedMixin, Base):
    """What-if simulation for a goal (never changes books of record)."""

    __tablename__ = "scenarios"
    __table_args__ = (
        CheckConstraint("is_book_of_record = 0", name="ck_scenarios_never_book_of_record"),
        ForeignKeyConstraint(
            ["firm_id", "goal_id"],
            ["goals.firm_id", "goals.id"],
            ondelete="CASCADE",
            name="fk_scenarios_goal",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    goal_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    assumptions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    method_version: Mapped[str] = mapped_column(String(64), nullable=False, default="det-v1")
    is_book_of_record: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
