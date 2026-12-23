"""Approvals module ORM models: Approval and ApprovalDecision."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Approval(FirmScopedMixin, Base):
    """Reusable multi-step approval workflow request."""

    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_approvals_firm_id_id"),
        ForeignKeyConstraint(
            ["firm_id", "requester_id"],
            ["users.firm_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_approvals_requester",
        ),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="SET NULL",
            name="fk_approvals_household",
        ),
        ForeignKeyConstraint(
            ["firm_id", "plan_id"],
            ["plans.firm_id", "plans.id"],
            ondelete="SET NULL",
            name="fk_approvals_plan",
        ),
        ForeignKeyConstraint(
            ["firm_id", "participant_id"],
            ["participants.firm_id", "participants.id"],
            ondelete="SET NULL",
            name="fk_approvals_participant",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    workflow_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    household_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    plan_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    participant_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    requester_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    required_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    payload_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApprovalDecision(FirmScopedMixin, Base):
    """Individual step decision on an approval request (self-approval banned by trigger)."""

    __tablename__ = "approval_decisions"
    __table_args__ = (
        UniqueConstraint("firm_id", "approval_id", "step_number", name="uq_approval_step"),
        UniqueConstraint("firm_id", "approval_id", "approver_id", name="uq_approval_approver"),
        ForeignKeyConstraint(
            ["firm_id", "approval_id"],
            ["approvals.firm_id", "approvals.id"],
            ondelete="CASCADE",
            name="fk_decision_approval",
        ),
        ForeignKeyConstraint(
            ["firm_id", "approver_id"],
            ["users.firm_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_decision_approver",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    approval_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
