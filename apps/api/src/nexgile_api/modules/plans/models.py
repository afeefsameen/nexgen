"""Plans module ORM models: Plan, PlanAdvisorAssignment, PlanSponsorRole, Participant."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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


class Plan(FirmScopedMixin, Base):
    """Institutional retirement plan (401k, 403b, cash balance)."""

    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("firm_id", "id", name="uq_plans_firm_id_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    plan_name: Mapped[str] = mapped_column(String(200), nullable=False)
    ein_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    plan_type: Mapped[str] = mapped_column(String(32), nullable=False)
    fiduciary_type: Mapped[str] = mapped_column(String(32), nullable=False)


class PlanAdvisorAssignment(FirmScopedMixin, Base):
    """Assigns an advisor team to a retirement plan."""

    __tablename__ = "plan_advisor_assignments"
    __table_args__ = (
        UniqueConstraint("firm_id", "plan_id", "team_id", name="uq_plan_advisor"),
        ForeignKeyConstraint(
            ["firm_id", "plan_id"],
            ["plans.firm_id", "plans.id"],
            ondelete="CASCADE",
            name="fk_paa_plan",
        ),
        ForeignKeyConstraint(
            ["firm_id", "team_id"],
            ["advisor_teams.firm_id", "advisor_teams.id"],
            ondelete="CASCADE",
            name="fk_paa_team",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    team_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    advisory_capacity: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class PlanSponsorRole(FirmScopedMixin, Base):
    """Sponsor/fiduciary/HR access role for a specific plan."""

    __tablename__ = "plan_sponsor_roles"
    __table_args__ = (
        UniqueConstraint("firm_id", "plan_id", "user_id", name="uq_plan_sponsor_role"),
        ForeignKeyConstraint(
            ["firm_id", "plan_id"],
            ["plans.firm_id", "plans.id"],
            ondelete="CASCADE",
            name="fk_psr_plan",
        ),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_psr_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    sponsor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    can_view_participant_pii: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )


class Participant(FirmScopedMixin, Base):
    """Retirement plan participant record with lineage and household-aggregation opt-in."""

    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_participants_firm_id_id"),
        UniqueConstraint("firm_id", "id", "plan_id", name="uq_participants_firm_id_plan"),
        UniqueConstraint("firm_id", "plan_id", "user_id", name="uq_participant_plan_user"),
        CheckConstraint("currency = 'USD'", name="ck_participants_currency_usd"),
        ForeignKeyConstraint(
            ["firm_id", "plan_id"],
            ["plans.firm_id", "plans.id"],
            ondelete="CASCADE",
            name="fk_participants_plan",
        ),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_participants_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    employment_status: Mapped[str] = mapped_column(String(32), nullable=False)
    vested_balance: Mapped[Decimal] = mapped_column(
        Numeric(19, 4), nullable=False, default=Decimal("0.0000")
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    # NEEDS_EXPERT_REVIEW: default household aggregation opt-in policy
    allow_household_aggregation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )
    data_source: Mapped[str] = mapped_column(String(64), nullable=False, default="seed")
    provider_status: Mapped[str] = mapped_column(String(32), nullable=False, default="current")
    as_of_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
