"""Advisor module ORM models: AdvisorTeam, AdvisorTeamMembership."""

from uuid import UUID, uuid4

from sqlalchemy import ForeignKeyConstraint, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


class AdvisorTeam(FirmScopedMixin, Base):
    """Advisory team within a firm."""

    __tablename__ = "advisor_teams"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_advisor_teams_firm_id_id"),
        ForeignKeyConstraint(
            ["firm_id", "lead_advisor_id"],
            ["users.firm_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_advisor_teams_lead",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    lead_advisor_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)


class AdvisorTeamMembership(FirmScopedMixin, Base):
    """Membership of an internal user on an advisor team."""

    __tablename__ = "advisor_team_memberships"
    __table_args__ = (
        UniqueConstraint("firm_id", "team_id", "user_id", name="uq_team_membership"),
        ForeignKeyConstraint(
            ["firm_id", "team_id"],
            ["advisor_teams.firm_id", "advisor_teams.id"],
            ondelete="CASCADE",
            name="fk_team_memberships_team",
        ),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_team_memberships_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    team_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    team_role: Mapped[str] = mapped_column(String(32), nullable=False)
