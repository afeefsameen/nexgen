"""Effective-dated configuration ORM model."""

from datetime import date
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import JSON, Date, ForeignKey, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from nexgile_api.core.db import Base, FirmScopedMixin


class EffectiveDatedConfig(FirmScopedMixin, Base):
    """Versioned, effective-dated configuration for limits, rates, and thresholds."""

    __tablename__ = "effective_dated_configs"
    __table_args__ = (
        UniqueConstraint(
            "firm_id",
            "namespace",
            "config_key",
            "effective_from",
            name="uq_config_firm_ns_key_from",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    namespace: Mapped[str] = mapped_column(String(64), nullable=False)
    config_key: Mapped[str] = mapped_column(String(128), nullable=False)
    config_value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="NEEDS_EXPERT_REVIEW"
    )
    source_citation: Mapped[str | None] = mapped_column(String(500), nullable=True)
