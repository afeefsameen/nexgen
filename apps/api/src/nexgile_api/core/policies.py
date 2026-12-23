"""Central deny-by-default read/write policies for every tenant-owned model."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPolicy:
    """Declares scoping and role-based read/write policy for a model table."""

    # scope_type: firm_only | household | plan | participant | multi_scope | document | auth_only
    scope_type: str
    read_roles: frozenset[str]
    write_roles: frozenset[str]
    immutable_scope_columns: tuple[str, ...] = (
        "firm_id",
        "household_id",
        "plan_id",
        "participant_id",
    )


ALL_AUTH_ROLES: frozenset[str] = frozenset({"*"})
ADMIN_ROLES: frozenset[str] = frozenset({"firm_admin"})
AUTH_SERVICE_ROLES: frozenset[str] = frozenset({"auth_service"})

MODEL_POLICIES: dict[str, ModelPolicy] = {
    "users": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "user_roles": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "sessions": ModelPolicy(
        scope_type="auth_only",
        read_roles=AUTH_SERVICE_ROLES,
        write_roles=AUTH_SERVICE_ROLES,
    ),
    "advisor_teams": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "advisor_team_memberships": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "households": ModelPolicy(
        scope_type="household",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "household_memberships": ModelPolicy(
        scope_type="household",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "household_advisor_assignments": ModelPolicy(
        scope_type="household",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "plans": ModelPolicy(
        scope_type="plan",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "plan_advisor_assignments": ModelPolicy(
        scope_type="plan",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "plan_sponsor_roles": ModelPolicy(
        scope_type="plan",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "participants": ModelPolicy(
        scope_type="participant",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "approvals": ModelPolicy(
        scope_type="multi_scope",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "approval_decisions": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "effective_dated_configs": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "audit_events": ModelPolicy(
        scope_type="multi_scope",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,  # insert allowed; update/delete blocked by DB triggers + policy
    ),
    "document_objects": ModelPolicy(
        scope_type="document",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "document_versions": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "background_jobs": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    # === Phase 1 Models ===
    "import_batches": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "correction_history": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "accounts": ModelPolicy(
        scope_type="multi_scope",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "account_balance_snapshots": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "account_access_grants": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ADMIN_ROLES,
    ),
    "holdings": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "holding_snapshots": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "tax_lots": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "transactions": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "portfolios": ModelPolicy(
        scope_type="household",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "portfolio_accounts": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "goals": ModelPolicy(
        scope_type="multi_scope",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "goal_account_links": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
    "scenarios": ModelPolicy(
        scope_type="firm_only",
        read_roles=ALL_AUTH_ROLES,
        write_roles=ALL_AUTH_ROLES,
    ),
}
