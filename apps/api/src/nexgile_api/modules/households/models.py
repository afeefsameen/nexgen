"""Households module ORM models."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Household(FirmScopedMixin, Base):
    """Client household within a firm."""

    __tablename__ = "households"
    __table_args__ = (UniqueConstraint("firm_id", "id", name="uq_households_firm_id_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class HouseholdMembership(FirmScopedMixin, Base):
    """Links a user to a household with a relationship role."""

    __tablename__ = "household_memberships"
    __table_args__ = (
        UniqueConstraint("firm_id", "household_id", "user_id", name="uq_household_membership"),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="CASCADE",
            name="fk_hm_household",
        ),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_hm_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    household_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    relationship_role: Mapped[str] = mapped_column(String(32), nullable=False)
    can_view_all_accounts: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class HouseholdAdvisorAssignment(FirmScopedMixin, Base):
    """Assigns an advisor team to a household."""

    __tablename__ = "household_advisor_assignments"
    __table_args__ = (
        UniqueConstraint("firm_id", "household_id", "team_id", name="uq_household_advisor"),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="CASCADE",
            name="fk_haa_household",
        ),
        ForeignKeyConstraint(
            ["firm_id", "team_id"],
            ["advisor_teams.firm_id", "advisor_teams.id"],
            ondelete="CASCADE",
            name="fk_haa_team",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    household_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    team_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
