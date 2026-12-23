"""Documents metadata & versioned storage ORM models."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Date,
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


class DocumentObject(FirmScopedMixin, Base):
    """Logical document record with retention and scope."""

    __tablename__ = "document_objects"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_doc_objects_firm_id_id"),
        ForeignKeyConstraint(
            ["firm_id", "household_id"],
            ["households.firm_id", "households.id"],
            ondelete="SET NULL",
            name="fk_doc_household",
        ),
        ForeignKeyConstraint(
            ["firm_id", "plan_id"],
            ["plans.firm_id", "plans.id"],
            ondelete="SET NULL",
            name="fk_doc_plan",
        ),
        ForeignKeyConstraint(
            ["firm_id", "created_by"],
            ["users.firm_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_doc_created_by",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    household_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    plan_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    retention_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class DocumentVersion(FirmScopedMixin, Base):
    """Immutable version of a document stored in local storage."""

    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("firm_id", "document_id", "version_number", name="uq_doc_version"),
        ForeignKeyConstraint(
            ["firm_id", "document_id"],
            ["document_objects.firm_id", "document_objects.id"],
            ondelete="CASCADE",
            name="fk_doc_version_parent",
        ),
        ForeignKeyConstraint(
            ["firm_id", "uploaded_by"],
            ["users.firm_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_doc_version_uploader",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    document_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(128), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
