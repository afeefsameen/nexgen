"""Idempotent development seed script (test data only, no real client data)."""

import asyncio
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import insert, select

from nexgile_api.core.db import get_engine
from nexgile_api.modules.advisor.models import AdvisorTeam, AdvisorTeamMembership
from nexgile_api.modules.approvals.models import Approval
from nexgile_api.modules.audit.models import AuditEvent
from nexgile_api.modules.configs.models import EffectiveDatedConfig
from nexgile_api.modules.households.models import (
    Household,
    HouseholdAdvisorAssignment,
    HouseholdMembership,
)
from nexgile_api.modules.identity.models import Firm, User, UserRole
from nexgile_api.modules.plans.models import (
    Participant,
    Plan,
    PlanAdvisorAssignment,
    PlanSponsorRole,
)

FIRM_ALPHA_ID = UUID("10000000-0000-0000-0000-000000000001")
FIRM_BETA_ID = UUID("10000000-0000-0000-0000-000000000002")

USER_CLIENT_ID = UUID("20000000-0000-0000-0000-000000000001")
USER_ADVISOR_ID = UUID("20000000-0000-0000-0000-000000000002")
USER_COMPLIANCE_ID = UUID("20000000-0000-0000-0000-000000000003")
USER_BETA_CLIENT_ID = UUID("20000000-0000-0000-0000-000000000004")

HH_ALPHA_1_ID = UUID("30000000-0000-0000-0000-000000000001")
HH_ALPHA_2_ID = UUID("30000000-0000-0000-0000-000000000002")
PLAN_ALPHA_1_ID = UUID("40000000-0000-0000-0000-000000000001")
TEAM_ALPHA_ID = UUID("50000000-0000-0000-0000-000000000001")


async def seed_dev() -> None:
    """Populate idempotent Phase 0B development test data."""
    engine = get_engine()
    async with engine.begin() as conn:
        existing = (
            await conn.execute(select(Firm.id).where(Firm.id == FIRM_ALPHA_ID))
        ).scalar_one_or_none()
        if existing is not None:
            return

        await conn.execute(
            insert(Firm),
            [
                {"id": FIRM_ALPHA_ID, "name": "Alpha Wealth Partners", "slug": "alpha-wealth"},
                {"id": FIRM_BETA_ID, "name": "Beta Capital Advisors", "slug": "beta-capital"},
            ],
        )
        await conn.execute(
            insert(User),
            [
                {
                    "id": USER_CLIENT_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "email": "client@alpha.test",
                    "full_name": "Elena Vance",
                    "default_user_group": "individual",
                    "mfa_enabled": True,
                },
                {
                    "id": USER_ADVISOR_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "email": "advisor@alpha.test",
                    "full_name": "Marcus Sterling",
                    "default_user_group": "internal",
                    "mfa_enabled": True,
                },
                {
                    "id": USER_COMPLIANCE_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "email": "compliance@alpha.test",
                    "full_name": "Nadia Patel",
                    "default_user_group": "internal",
                    "mfa_enabled": True,
                },
                {
                    "id": USER_BETA_CLIENT_ID,
                    "firm_id": FIRM_BETA_ID,
                    "email": "client@beta.test",
                    "full_name": "Owen Mercer",
                    "default_user_group": "individual",
                    "mfa_enabled": False,
                },
            ],
        )
        await conn.execute(
            insert(UserRole),
            [
                # Multi-role user: both individual client and institutional plan sponsor admin
                {
                    "id": UUID("60000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "user_id": USER_CLIENT_ID,
                    "user_group": "individual",
                    "role_name": "client_primary",
                },
                {
                    "id": UUID("60000000-0000-0000-0000-000000000002"),
                    "firm_id": FIRM_ALPHA_ID,
                    "user_id": USER_CLIENT_ID,
                    "user_group": "institutional",
                    "role_name": "plan_sponsor_admin",
                },
                {
                    "id": UUID("60000000-0000-0000-0000-000000000003"),
                    "firm_id": FIRM_ALPHA_ID,
                    "user_id": USER_ADVISOR_ID,
                    "user_group": "internal",
                    "role_name": "advisor_lead",
                },
                {
                    "id": UUID("60000000-0000-0000-0000-000000000004"),
                    "firm_id": FIRM_ALPHA_ID,
                    "user_id": USER_COMPLIANCE_ID,
                    "user_group": "internal",
                    "role_name": "compliance_officer",
                },
                {
                    "id": UUID("60000000-0000-0000-0000-000000000005"),
                    "firm_id": FIRM_BETA_ID,
                    "user_id": USER_BETA_CLIENT_ID,
                    "user_group": "individual",
                    "role_name": "client_primary",
                },
            ],
        )
        await conn.execute(
            insert(AdvisorTeam),
            [
                {
                    "id": TEAM_ALPHA_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "name": "Private Client Team East",
                    "lead_advisor_id": USER_ADVISOR_ID,
                }
            ],
        )
        await conn.execute(
            insert(AdvisorTeamMembership),
            [
                {
                    "id": UUID("61000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "team_id": TEAM_ALPHA_ID,
                    "user_id": USER_ADVISOR_ID,
                    "team_role": "lead",
                }
            ],
        )
        await conn.execute(
            insert(Household),
            [
                {
                    "id": HH_ALPHA_1_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "name": "Vance Family Household",
                    "tier": "private_wealth",
                },
                {
                    "id": HH_ALPHA_2_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "name": "Other Alpha Household",
                    "tier": "standard",
                },
            ],
        )
        await conn.execute(
            insert(HouseholdMembership),
            [
                {
                    "id": UUID("62000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "household_id": HH_ALPHA_1_ID,
                    "user_id": USER_CLIENT_ID,
                    "relationship_role": "primary",
                    "can_view_all_accounts": True,
                }
            ],
        )
        await conn.execute(
            insert(HouseholdAdvisorAssignment),
            [
                {
                    "id": UUID("63000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "household_id": HH_ALPHA_1_ID,
                    "team_id": TEAM_ALPHA_ID,
                    "status": "active",
                }
            ],
        )
        await conn.execute(
            insert(Plan),
            [
                {
                    "id": PLAN_ALPHA_1_ID,
                    "firm_id": FIRM_ALPHA_ID,
                    "plan_name": "Vance Precision 401(k) Plan",
                    "ein_encrypted": "enc:99-0000001",
                    "plan_type": "401k",
                    "fiduciary_type": "3_38",
                }
            ],
        )
        await conn.execute(
            insert(PlanAdvisorAssignment),
            [
                {
                    "id": UUID("64000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "plan_id": PLAN_ALPHA_1_ID,
                    "team_id": TEAM_ALPHA_ID,
                    "advisory_capacity": "3_38",
                    "status": "active",
                }
            ],
        )
        await conn.execute(
            insert(PlanSponsorRole),
            [
                {
                    "id": UUID("65000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "plan_id": PLAN_ALPHA_1_ID,
                    "user_id": USER_CLIENT_ID,
                    "sponsor_role": "admin",
                    "can_view_participant_pii": False,
                }
            ],
        )
        await conn.execute(
            insert(Participant),
            [
                {
                    "id": UUID("66000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "plan_id": PLAN_ALPHA_1_ID,
                    "user_id": USER_CLIENT_ID,
                    "employment_status": "active",
                    "vested_balance": Decimal("142500.0000"),
                    "currency": "USD",
                }
            ],
        )
        await conn.execute(
            insert(Approval),
            [
                {
                    "id": UUID("70000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "workflow_type": "rebalance",
                    "target_type": "household",
                    "target_id": HH_ALPHA_1_ID,
                    "household_id": HH_ALPHA_1_ID,
                    "requester_id": USER_ADVISOR_ID,
                    "required_steps": 1,
                    "status": "pending",
                    "payload_snapshot": {"summary": "Q4 Tax-Aware Rebalance Proposal"},
                }
            ],
        )
        await conn.execute(
            insert(EffectiveDatedConfig),
            [
                {
                    "id": UUID("80000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "namespace": "security",
                    "config_key": "session_ttl_minutes",
                    "config_value": {"minutes": 30},
                    "effective_from": date(2026, 1, 1),
                    "review_status": "NEEDS_EXPERT_REVIEW",
                    "source_citation": "Phase 0 baseline",
                }
            ],
        )
        await conn.execute(
            insert(AuditEvent),
            [
                {
                    "id": UUID("90000000-0000-0000-0000-000000000001"),
                    "firm_id": FIRM_ALPHA_ID,
                    "actor_id": USER_ADVISOR_ID,
                    "actor_role": "advisor_lead",
                    "action": "seed.initialized",
                    "target_type": "household",
                    "target_id": HH_ALPHA_1_ID,
                    "household_id": HH_ALPHA_1_ID,
                    "after_state": {"note": "Development seed initialized"},
                }
            ],
        )


if __name__ == "__main__":
    asyncio.run(seed_dev())
