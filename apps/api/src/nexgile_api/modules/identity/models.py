"""Identity module ORM models: Firm, User, UserRole, Session."""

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


class Firm(Base):
    """Top-level tenant firm."""

    __tablename__ = "firms"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class User(FirmScopedMixin, Base):
    """Platform user belonging to a firm."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("firm_id", "id", name="uq_users_firm_id_id"),
        UniqueConstraint("firm_id", "email", name="uq_users_firm_email"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    firm_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("firms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    default_user_group: Mapped[str] = mapped_column(
        String(32), nullable=False, default="individual"
    )
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class UserRole(FirmScopedMixin, Base):
    """Allows a user to hold multiple roles across individual, institutional, and internal."""

    __tablename__ = "user_roles"
    __table_args__ = (
        UniqueConstraint("firm_id", "user_id", "role_name", name="uq_user_roles_firm_user_role"),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_user_roles_user",
        ),
        ForeignKeyConstraint(
            ["firm_id", "granted_by"],
            ["users.firm_id", "users.id"],
            ondelete="SET NULL",
            name="fk_user_roles_granted_by",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    user_group: Mapped[str] = mapped_column(String(32), nullable=False)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    granted_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)


class AuthSession(FirmScopedMixin, Base):
    """Authenticated user session."""

    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_sessions_token_hash"),
        ForeignKeyConstraint(
            ["firm_id", "user_id"],
            ["users.firm_id", "users.id"],
            ondelete="CASCADE",
            name="fk_sessions_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    active_user_group: Mapped[str] = mapped_column(String(32), nullable=False)
    mfa_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
