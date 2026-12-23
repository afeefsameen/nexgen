"""Idempotent development seed script (test data only, no real client data)."""

import asyncio
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import insert, select

from nexgile_api.core.db import get_engine
from nexgile_api.modules.accounts.models import (
    Account,
    AccountBalanceSnapshot,
    Custodian,
    Holding,
    Instrument,
    TaxLot,
    Transaction,
)
from nexgile_api.modules.advisor.models import AdvisorTeam, AdvisorTeamMembership
from nexgile_api.modules.approvals.models import Approval
from nexgile_api.modules.audit.models import AuditEvent
from nexgile_api.modules.configs.models import EffectiveDatedConfig
from nexgile_api.modules.goals.models import Goal, GoalAccountLink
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
from nexgile_api.modules.portfolio.models import Benchmark, Portfolio, PortfolioAccount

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

CUSTODIAN_SCHWAB_ID = UUID("a0000000-0000-0000-0000-000000000001")
INST_VTI_ID = UUID("b0000000-0000-0000-0000-000000000001")
INST_BND_ID = UUID("b0000000-0000-0000-0000-000000000002")
BENCH_6040_ID = UUID("c0000000-0000-0000-0000-000000000001")

ACCT_TAXABLE_ID = UUID("d0000000-0000-0000-0000-000000000001")
ACCT_ROTH_ID = UUID("d0000000-0000-0000-0000-000000000002")
ACCT_MORTGAGE_ID = UUID("d0000000-0000-0000-0000-000000000003")
ACCT_CREDIT_ID = UUID("d0000000-0000-0000-0000-000000000004")

HOLD_VTI_ID = UUID("e0000000-0000-0000-0000-000000000001")
HOLD_BND_ID = UUID("e0000000-0000-0000-0000-000000000002")


async def seed_dev() -> None:
    """Populate idempotent Phase 0B + Phase 1 development test data."""
    engine = get_engine()
    async with engine.begin() as conn:
        existing_firm = (
            await conn.execute(select(Firm.id).where(Firm.id == FIRM_ALPHA_ID))
        ).scalar_one_or_none()
        if existing_firm is None:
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

        # Phase 1 Seed Data (idempotent)
        existing_acct = (
            await conn.execute(select(Account.id).where(Account.id == ACCT_TAXABLE_ID))
        ).scalar_one_or_none()
        if existing_acct is None:
            await conn.execute(
                insert(Custodian),
                [
                    {
                        "id": CUSTODIAN_SCHWAB_ID,
                        "code": "MOCK_CUST",
                        "name": "Mock Private Custodian",
                    }
                ],
            )
            await conn.execute(
                insert(Instrument),
                [
                    {
                        "id": INST_VTI_ID,
                        "symbol": "VTI",
                        "name": "Vanguard Total Stock Market ETF",
                        "asset_class": "US Equity",
                        "sector": "Broad Market",
                        "geography": "US",
                        "currency": "USD",
                    },
                    {
                        "id": INST_BND_ID,
                        "symbol": "BND",
                        "name": "Vanguard Total Bond Market ETF",
                        "asset_class": "Fixed Income",
                        "sector": "Investment Grade",
                        "geography": "US",
                        "currency": "USD",
                    },
                ],
            )
            await conn.execute(
                insert(Benchmark),
                [
                    {
                        "id": BENCH_6040_ID,
                        "code": "BM_60_40",
                        "name": "60/40 Balanced",
                        "currency": "USD",
                    }
                ],
            )
            await conn.execute(
                insert(Account),
                [
                    {
                        "id": ACCT_TAXABLE_ID,
                        "firm_id": FIRM_ALPHA_ID,
                        "household_id": HH_ALPHA_1_ID,
                        "custodian_id": CUSTODIAN_SCHWAB_ID,
                        "provider_account_id": "MOCK-TAX-001",
                        "account_number_encrypted": "enc:1001",
                        "account_mask": "••••4821",
                        "name": "Vance Joint Brokerage",
                        "account_type": "taxable",
                        "account_category": "asset",
                        "market_value": Decimal("1250000.0000"),
                        "currency": "USD",
                    },
                    {
                        "id": ACCT_ROTH_ID,
                        "firm_id": FIRM_ALPHA_ID,
                        "household_id": HH_ALPHA_1_ID,
                        "custodian_id": CUSTODIAN_SCHWAB_ID,
                        "provider_account_id": "MOCK-ROTH-002",
                        "account_number_encrypted": "enc:1002",
                        "account_mask": "••••9104",
                        "name": "Elena Roth IRA",
                        "account_type": "roth",
                        "account_category": "asset",
                        "market_value": Decimal("380000.0000"),
                        "currency": "USD",
                    },
                    {
                        "id": ACCT_MORTGAGE_ID,
                        "firm_id": FIRM_ALPHA_ID,
                        "household_id": HH_ALPHA_1_ID,
                        "custodian_id": CUSTODIAN_SCHWAB_ID,
                        "provider_account_id": "MOCK-MTG-003",
                        "account_number_encrypted": "enc:1003",
                        "account_mask": "••••3310",
                        "name": "Primary Residence Mortgage",
                        "account_type": "mortgage",
                        "account_category": "liability",
                        "market_value": Decimal("-420000.0000"),
                        "currency": "USD",
                    },
                    {
                        "id": ACCT_CREDIT_ID,
                        "firm_id": FIRM_ALPHA_ID,
                        "household_id": HH_ALPHA_1_ID,
                        "custodian_id": CUSTODIAN_SCHWAB_ID,
                        "provider_account_id": "MOCK-CRD-004",
                        "account_number_encrypted": "enc:1004",
                        "account_mask": "••••7712",
                        "name": "Private Reserve Card",
                        "account_type": "credit",
                        "account_category": "liability",
                        "market_value": Decimal("-4850.0000"),
                        "currency": "USD",
                    },
                ],
            )

            # 6 monthly balance snapshots for interactive Net-Worth Timeline
            timeline_dates = [
                (
                    date(2026, 7, 31),
                    Decimal("1120000"),
                    Decimal("340000"),
                    Decimal("-432000"),
                    Decimal("-6100"),
                ),
                (
                    date(2026, 8, 31),
                    Decimal("1145000"),
                    Decimal("348000"),
                    Decimal("-429500"),
                    Decimal("-5400"),
                ),
                (
                    date(2026, 9, 30),
                    Decimal("1130000"),
                    Decimal("345000"),
                    Decimal("-427000"),
                    Decimal("-5900"),
                ),
                (
                    date(2026, 10, 31),
                    Decimal("1185000"),
                    Decimal("362000"),
                    Decimal("-424500"),
                    Decimal("-5100"),
                ),
                (
                    date(2026, 11, 30),
                    Decimal("1220000"),
                    Decimal("372000"),
                    Decimal("-422000"),
                    Decimal("-4950"),
                ),
                (
                    date(2026, 12, 23),
                    Decimal("1250000"),
                    Decimal("380000"),
                    Decimal("-420000"),
                    Decimal("-4850"),
                ),
            ]
            snaps = []
            for d, tax_v, roth_v, mtg_v, crd_v in timeline_dates:
                snaps.extend(
                    [
                        {
                            "id": uuid4(),
                            "firm_id": FIRM_ALPHA_ID,
                            "account_id": ACCT_TAXABLE_ID,
                            "as_of_date": d,
                            "market_value": tax_v,
                            "currency": "USD",
                        },
                        {
                            "id": uuid4(),
                            "firm_id": FIRM_ALPHA_ID,
                            "account_id": ACCT_ROTH_ID,
                            "as_of_date": d,
                            "market_value": roth_v,
                            "currency": "USD",
                        },
                        {
                            "id": uuid4(),
                            "firm_id": FIRM_ALPHA_ID,
                            "account_id": ACCT_MORTGAGE_ID,
                            "as_of_date": d,
                            "market_value": mtg_v,
                            "currency": "USD",
                        },
                        {
                            "id": uuid4(),
                            "firm_id": FIRM_ALPHA_ID,
                            "account_id": ACCT_CREDIT_ID,
                            "as_of_date": d,
                            "market_value": crd_v,
                            "currency": "USD",
                        },
                    ]
                )
            await conn.execute(insert(AccountBalanceSnapshot), snaps)

            await conn.execute(
                insert(Holding),
                [
                    {
                        "id": HOLD_VTI_ID,
                        "firm_id": FIRM_ALPHA_ID,
                        "account_id": ACCT_TAXABLE_ID,
                        "instrument_id": INST_VTI_ID,
                        "quantity": Decimal("3000.00000000"),
                        "market_price": Decimal("285.0000"),
                        "market_value": Decimal("855000.0000"),
                        "cost_basis_total": Decimal("660000.0000"),
                        "currency": "USD",
                    },
                    {
                        "id": HOLD_BND_ID,
                        "firm_id": FIRM_ALPHA_ID,
                        "account_id": ACCT_TAXABLE_ID,
                        "instrument_id": INST_BND_ID,
                        "quantity": Decimal("5000.00000000"),
                        "market_price": Decimal("79.0000"),
                        "market_value": Decimal("395000.0000"),
                        "cost_basis_total": Decimal("405000.0000"),
                        "currency": "USD",
                    },
                ],
            )
            await conn.execute(
                insert(TaxLot),
                [
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "holding_id": HOLD_VTI_ID,
                        "quantity": Decimal("2000.00000000"),
                        "cost_basis_per_unit": Decimal("205.0000"),
                        "currency": "USD",
                        "acquired_date": date(2023, 4, 10),
                        "term": "long",
                    },
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "holding_id": HOLD_VTI_ID,
                        "quantity": Decimal("1000.00000000"),
                        "cost_basis_per_unit": Decimal("250.0000"),
                        "currency": "USD",
                        "acquired_date": date(2026, 6, 15),
                        "term": "short",
                    },
                ],
            )
            await conn.execute(
                insert(Transaction),
                [
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "account_id": ACCT_TAXABLE_ID,
                        "instrument_id": INST_VTI_ID,
                        "provider_txn_id": "SEED-TXN-001",
                        "txn_type": "buy",
                        "quantity": Decimal("1000.00000000"),
                        "amount": Decimal("-250000.0000"),
                        "currency": "USD",
                        "trade_date": date(2026, 6, 15),
                    }
                ],
            )

            port_id = UUID("f0000000-0000-0000-0000-000000000001")
            await conn.execute(
                insert(Portfolio),
                [
                    {
                        "id": port_id,
                        "firm_id": FIRM_ALPHA_ID,
                        "household_id": HH_ALPHA_1_ID,
                        "benchmark_id": BENCH_6040_ID,
                        "name": "Vance Core Portfolio",
                    }
                ],
            )
            await conn.execute(
                insert(PortfolioAccount),
                [
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "portfolio_id": port_id,
                        "account_id": ACCT_TAXABLE_ID,
                    },
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "portfolio_id": port_id,
                        "account_id": ACCT_ROTH_ID,
                    },
                ],
            )

            goal_ret_id = UUID("g0000000-0000-0000-0000-000000000001".replace("g", "a"))
            await conn.execute(
                insert(Goal),
                [
                    {
                        "id": goal_ret_id,
                        "firm_id": FIRM_ALPHA_ID,
                        "household_id": HH_ALPHA_1_ID,
                        "goal_type": "retirement",
                        "name": "Financial Independence at 60",
                        "target_amount": Decimal("2500000.0000"),
                        "currency": "USD",
                        "target_date": date(2038, 12, 31),
                        "priority": 1,
                    }
                ],
            )
            await conn.execute(
                insert(GoalAccountLink),
                [
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "goal_id": goal_ret_id,
                        "account_id": ACCT_TAXABLE_ID,
                        "allocation_pct": Decimal("100.0000"),
                    },
                    {
                        "id": uuid4(),
                        "firm_id": FIRM_ALPHA_ID,
                        "goal_id": goal_ret_id,
                        "account_id": ACCT_ROTH_ID,
                        "allocation_pct": Decimal("100.0000"),
                    },
                ],
            )


if __name__ == "__main__":
    asyncio.run(seed_dev())
