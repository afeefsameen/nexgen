"""Add SQLite triggers blocking UPDATE and DELETE on audit_events.

Revision ID: c19a3e8f1024
Revises: b4872e278a62
Create Date: 2026-12-23 12:20:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c19a3e8f1024"
down_revision: Union[str, Sequence[str], None] = "b4872e278a62"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_update
            BEFORE UPDATE ON audit_events
            FOR EACH ROW
            BEGIN
                SELECT RAISE(ABORT, 'audit_events is append-only; UPDATE is forbidden');
            END;
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_delete
            BEFORE DELETE ON audit_events
            FOR EACH ROW
            BEGIN
                SELECT RAISE(ABORT, 'audit_events is append-only; DELETE is forbidden');
            END;
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_audit_events_no_delete"))
    op.execute(sa.text("DROP TRIGGER IF EXISTS trg_audit_events_no_update"))
