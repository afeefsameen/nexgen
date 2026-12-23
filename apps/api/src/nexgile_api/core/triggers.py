"""SQLite triggers for Phase 0A invariants (approvals + immutable audit_events)."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

TRIGGER_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TRIGGER IF NOT EXISTS trg_approvals_immutable_requester
    BEFORE UPDATE ON approvals
    FOR EACH ROW
    WHEN NEW.requester_id != OLD.requester_id OR NEW.firm_id != OLD.firm_id
    BEGIN
        SELECT RAISE(ABORT, 'requester_id and firm_id on approvals are immutable');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_approval_decisions_no_self_approval_ins
    BEFORE INSERT ON approval_decisions
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'Requester cannot approve their own request')
        WHERE EXISTS (
            SELECT 1 FROM approvals a
            WHERE a.id = NEW.approval_id
              AND a.requester_id = NEW.approver_id
        );
        SELECT RAISE(ABORT, 'Decision firm_id must match approval firm_id')
        WHERE EXISTS (
            SELECT 1 FROM approvals a
            WHERE a.id = NEW.approval_id
              AND a.firm_id != NEW.firm_id
        );
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_approval_decisions_no_self_approval_upd
    BEFORE UPDATE ON approval_decisions
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'Requester cannot approve their own request')
        WHERE EXISTS (
            SELECT 1 FROM approvals a
            WHERE a.id = NEW.approval_id
              AND a.requester_id = NEW.approver_id
        );
        SELECT RAISE(ABORT, 'Decision firm_id must match approval firm_id')
        WHERE EXISTS (
            SELECT 1 FROM approvals a
            WHERE a.id = NEW.approval_id
              AND a.firm_id != NEW.firm_id
        );
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_update
    BEFORE UPDATE ON audit_events
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'audit_events is append-only; UPDATE is forbidden');
    END;
    """,
    """
    CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_delete
    BEFORE DELETE ON audit_events
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'audit_events is append-only; DELETE is forbidden');
    END;
    """,
)


async def apply_sqlite_triggers(conn: AsyncConnection) -> None:
    """Create Phase 0A SQLite triggers idempotently."""
    for stmt in TRIGGER_STATEMENTS:
        await conn.execute(text(stmt))
