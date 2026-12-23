"""ScopedRepository: the sole database interface exposed to domain modules.

Exposes only get, list, count, add, update, delete, flush, commit, plus named
complex query methods. Never exposes AsyncSession, sync_session, run_sync, or Select.
"""

from builtins import list as py_list
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import func, or_, select

from nexgile_api.core.context import ExecutionContext, _preauth_lookup_scope, get_context
from nexgile_api.core.db import FirmScopedMixin, NexgileAsyncSession
from nexgile_api.core.errors import PermissionDeniedError, TenantContextError
from nexgile_api.core.policies import MODEL_POLICIES

TModel = TypeVar("TModel", bound=FirmScopedMixin)

# NEEDS_EXPERT_REVIEW: minimum group size before returning aggregate metrics
MIN_AGGREGATE_GROUP_SIZE = 5


@dataclass(frozen=True)
class PlanAggregateResult:
    """Aggregate-only plan metrics returned by named repository query."""

    plan_id: UUID
    participant_count: int
    total_vested_balance: Decimal | None
    suppressed: bool


@dataclass(frozen=True)
class PlanCensusRow:
    """No-balance participant census row returned by named repository query."""

    participant_id: UUID
    user_id: UUID
    employment_status: str


@dataclass(frozen=True)
class LoginLookupResult:
    """Minimal fields returned by pre-auth login lookup."""

    firm_id: UUID
    user_id: UUID
    is_active: bool
    mfa_enabled: bool
    roles: frozenset[str]


@dataclass(frozen=True)
class SessionLookupResult:
    """Minimal fields returned by pre-auth session lookup."""

    session_id: UUID
    firm_id: UUID
    user_id: UUID
    active_user_group: str
    mfa_verified: bool
    roles: frozenset[str]


@dataclass(frozen=True)
class ResolvedUserScopes:
    """Resolved household, plan, participant, and compliance scopes for a user."""

    authorized_household_ids: frozenset[UUID]
    authorized_plan_ids: frozenset[UUID]
    authorized_participant_ids: frozenset[UUID]
    is_firm_wide_compliance: bool
    available_user_groups: frozenset[str]


@dataclass(frozen=True)
class NetWorthPoint:
    """Single date point on the household Net-Worth Timeline."""

    as_of_date: date
    assets_total: Decimal
    liabilities_total: Decimal
    net_worth: Decimal


@dataclass(frozen=True)
class HoldingWithInstrument:
    """Holding joined with instrument metadata."""

    id: UUID
    account_id: UUID
    symbol: str
    instrument_name: str
    asset_class: str
    quantity: Decimal
    market_price: Decimal
    market_value: Decimal
    cost_basis_total: Decimal
    unrealized_gain: Decimal
    as_of_at: datetime


@dataclass(frozen=True)
class GoalSummaryRow:
    """Goal with calculated funded amount from linked accounts."""

    id: UUID
    goal_type: str
    name: str
    target_amount: Decimal
    funded_amount: Decimal
    target_date: date
    priority: int


def _require_policy_and_role(
    model: type[FirmScopedMixin],
    *,
    write: bool,
    ctx: ExecutionContext,
) -> None:
    if ctx.firm_id is None:
        raise TenantContextError("firm_id required in ExecutionContext")
    if write and ctx.is_firm_wide_compliance:
        raise PermissionDeniedError("Compliance is firm-wide read-only")

    table_name = getattr(model, "__tablename__", "")
    policy = MODEL_POLICIES.get(table_name)
    if policy is None:
        raise PermissionDeniedError(f"No access policy declared for table '{table_name}'")

    allowed = policy.write_roles if write else policy.read_roles
    if not allowed:
        raise PermissionDeniedError(f"Operation not permitted on '{table_name}'")
    if "*" in allowed:
        return
    if "auth_service" in allowed and ctx.is_auth_service:
        return
    if not (allowed & ctx.roles):
        raise PermissionDeniedError(f"Actor lacks permission for '{table_name}'")


class ScopedRepository:
    """Single-model CRUD + named complex queries with built-in scope and role checks."""

    def __init__(self, session: NexgileAsyncSession) -> None:
        self._session = session

    async def get(self, model: type[TModel], pk: UUID) -> TModel | None:
        """Fetch one model instance by primary key within current scope."""
        _require_policy_and_role(model, write=False, ctx=get_context())
        return await self._session.get(model, pk)

    async def list(
        self,
        model: type[TModel],
        *,
        filters: dict[str, Any] | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> py_list[TModel]:
        """List model instances matching equality filters within current scope."""
        _require_policy_and_role(model, write=False, ctx=get_context())
        stmt = select(model)
        if filters:
            for col_name, val in filters.items():
                stmt = stmt.where(getattr(model, col_name) == val)
        stmt = stmt.limit(limit).offset(offset)
        return py_list((await self._session.execute(stmt)).scalars().all())

    async def count(
        self,
        model: type[TModel],
        *,
        filters: dict[str, Any] | None = None,
    ) -> int:
        """Count model instances matching equality filters within current scope."""
        _require_policy_and_role(model, write=False, ctx=get_context())
        stmt = select(func.count()).select_from(model)
        if filters:
            for col_name, val in filters.items():
                stmt = stmt.where(getattr(model, col_name) == val)
        return int((await self._session.execute(stmt)).scalar_one() or 0)

    def add(self, instance: TModel) -> None:
        """Stage a new model instance after checking write role and firm scope."""
        _require_policy_and_role(type(instance), write=True, ctx=get_context())
        self._session.add(instance)

    async def update(self, instance: TModel, **fields: Any) -> TModel:
        """Update non-scope attributes on an instance after checking write policy."""
        ctx = get_context()
        model = type(instance)
        _require_policy_and_role(model, write=True, ctx=ctx)
        table_name = getattr(model, "__tablename__", "")
        policy = MODEL_POLICIES[table_name]
        for key, value in fields.items():
            if key in policy.immutable_scope_columns:
                raise PermissionDeniedError(f"Scope column '{key}' is immutable after insert")
            setattr(instance, key, value)
        await self._session.flush()
        return instance

    async def delete(self, instance: TModel) -> None:
        """Delete an instance after checking write policy."""
        _require_policy_and_role(type(instance), write=True, ctx=get_context())
        await self._session.delete(instance)
        await self._session.flush()

    async def flush(self) -> None:
        """Flush staged changes."""
        await self._session.flush()

    async def commit(self) -> None:
        """Commit current transaction."""
        await self._session.commit()

    # === Named Complex Query Methods ===

    async def get_plan_aggregate_metrics(self, *, plan_id: UUID) -> PlanAggregateResult:
        """Named query: aggregate-only plan metrics with small-group suppression."""
        from nexgile_api.modules.plans.models import Participant, PlanSponsorRole

        ctx = get_context()
        if ctx.firm_id is None or ctx.user_id is None:
            raise TenantContextError("firm_id and user_id context required")

        sponsor = (
            await self._session.execute(
                select(PlanSponsorRole).where(
                    PlanSponsorRole.firm_id == ctx.firm_id,
                    PlanSponsorRole.plan_id == plan_id,
                    PlanSponsorRole.user_id == ctx.user_id,
                )
            )
        ).scalar_one_or_none()
        if sponsor is None and "compliance_officer" not in ctx.roles:
            raise PermissionDeniedError("Not authorized to view plan aggregate metrics")

        agg_row: Any = (
            await self._session.execute(
                select(
                    func.count(Participant.id),
                    func.coalesce(func.sum(Participant.vested_balance), Decimal("0.0000")),
                ).where(
                    Participant.firm_id == ctx.firm_id,
                    Participant.plan_id == plan_id,
                )
            )
        ).one()
        count_val = int(agg_row[0] or 0)
        if count_val < MIN_AGGREGATE_GROUP_SIZE:
            return PlanAggregateResult(
                plan_id=plan_id,
                participant_count=count_val,
                total_vested_balance=None,
                suppressed=True,
            )
        return PlanAggregateResult(
            plan_id=plan_id,
            participant_count=count_val,
            total_vested_balance=Decimal(str(agg_row[1])),
            suppressed=False,
        )

    async def get_plan_census(self, *, plan_id: UUID) -> py_list[PlanCensusRow]:
        """Named query: no-balance participant census."""
        from nexgile_api.modules.plans.models import Participant, PlanSponsorRole

        ctx = get_context()
        if ctx.firm_id is None or ctx.user_id is None:
            raise TenantContextError("firm_id and user_id context required")

        sponsor = (
            await self._session.execute(
                select(PlanSponsorRole).where(
                    PlanSponsorRole.firm_id == ctx.firm_id,
                    PlanSponsorRole.plan_id == plan_id,
                    PlanSponsorRole.user_id == ctx.user_id,
                )
            )
        ).scalar_one_or_none()
        if sponsor is None:
            raise PermissionDeniedError("Not authorized to view plan census")

        rows: Sequence[Any] = (
            await self._session.execute(
                select(
                    Participant.id,
                    Participant.user_id,
                    Participant.employment_status,
                ).where(
                    Participant.firm_id == ctx.firm_id,
                    Participant.plan_id == plan_id,
                )
            )
        ).all()
        return [
            PlanCensusRow(participant_id=r[0], user_id=r[1], employment_status=r[2]) for r in rows
        ]

    async def get_household_aggregatable_participants(
        self, *, household_id: UUID
    ) -> py_list[Any]:
        """Named query: participant records opted into household aggregation."""
        from nexgile_api.modules.households.models import HouseholdMembership
        from nexgile_api.modules.plans.models import Participant

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id context required")

        stmt = (
            select(Participant)
            .join(
                HouseholdMembership,
                (HouseholdMembership.user_id == Participant.user_id)
                & (HouseholdMembership.firm_id == Participant.firm_id),
            )
            .where(
                Participant.firm_id == ctx.firm_id,
                HouseholdMembership.household_id == household_id,
                HouseholdMembership.relationship_role.in_(("primary", "spouse")),
                Participant.allow_household_aggregation.is_(True),
            )
        )
        return py_list((await self._session.execute(stmt)).scalars().all())

    async def get_max_document_version(self, *, document_id: UUID) -> int:
        """Named query: highest version_number for a document in current firm."""
        from nexgile_api.modules.documents.models import DocumentVersion

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id context required")

        val = (
            await self._session.execute(
                select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
                    DocumentVersion.firm_id == ctx.firm_id,
                    DocumentVersion.document_id == document_id,
                )
            )
        ).scalar_one()
        return int(val or 0)

    async def lookup_user_for_login(
        self, *, firm_slug: str, verified_email: str
    ) -> LoginLookupResult | None:
        """Narrow pre-auth login lookup."""
        from nexgile_api.modules.identity.models import Firm, User, UserRole

        with _preauth_lookup_scope():
            firm: Any = (
                await self._session.execute(
                    select(Firm.id, Firm.is_active).where(Firm.slug == firm_slug)
                )
            ).one_or_none()
            if firm is None or not firm[1]:
                return None
            firm_id: UUID = firm[0]

            user_row: Any = (
                await self._session.execute(
                    select(User.id, User.is_active, User.mfa_enabled).where(
                        User.firm_id == firm_id,
                        User.email == verified_email,
                    )
                )
            ).one_or_none()
            if user_row is None:
                return None

            user_id, is_active, mfa_enabled = user_row
            role_rows = (
                await self._session.execute(
                    select(UserRole.role_name).where(
                        UserRole.firm_id == firm_id,
                        UserRole.user_id == user_id,
                        UserRole.is_active.is_(True),
                    )
                )
            ).scalars().all()
            return LoginLookupResult(
                firm_id=firm_id,
                user_id=user_id,
                is_active=bool(is_active),
                mfa_enabled=bool(mfa_enabled),
                roles=frozenset(role_rows),
            )

    async def lookup_session_by_token(
        self, *, token_hash: str
    ) -> SessionLookupResult | None:
        """Narrow pre-auth session lookup."""
        from nexgile_api.modules.identity.models import AuthSession, UserRole

        now = datetime.now(UTC)
        with _preauth_lookup_scope():
            sess_row: Any = (
                await self._session.execute(
                    select(
                        AuthSession.id,
                        AuthSession.firm_id,
                        AuthSession.user_id,
                        AuthSession.active_user_group,
                        AuthSession.mfa_verified,
                        AuthSession.expires_at,
                        AuthSession.revoked_at,
                    ).where(AuthSession.token_hash == token_hash)
                )
            ).one_or_none()
            if sess_row is None:
                return None

            (
                session_id,
                firm_id,
                user_id,
                active_group,
                mfa_verified,
                expires_at,
                revoked_at,
            ) = sess_row
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            if revoked_at is not None or expires_at <= now:
                return None

            role_rows = (
                await self._session.execute(
                    select(UserRole.role_name).where(
                        UserRole.firm_id == firm_id,
                        UserRole.user_id == user_id,
                        UserRole.is_active.is_(True),
                    )
                )
            ).scalars().all()
            return SessionLookupResult(
                session_id=session_id,
                firm_id=firm_id,
                user_id=user_id,
                active_user_group=active_group,
                mfa_verified=bool(mfa_verified),
                roles=frozenset(role_rows),
            )

    async def resolve_user_scopes(
        self, *, firm_id: UUID, user_id: UUID, roles: frozenset[str]
    ) -> ResolvedUserScopes:
        """Resolve household, plan, participant, and compliance scopes for a user."""
        from nexgile_api.modules.advisor.models import AdvisorTeamMembership
        from nexgile_api.modules.households.models import (
            HouseholdAdvisorAssignment,
            HouseholdMembership,
        )
        from nexgile_api.modules.identity.models import UserRole
        from nexgile_api.modules.plans.models import (
            Participant,
            PlanAdvisorAssignment,
            PlanSponsorRole,
        )

        with _preauth_lookup_scope():
            hh_direct = (
                await self._session.execute(
                    select(HouseholdMembership.household_id).where(
                        HouseholdMembership.firm_id == firm_id,
                        HouseholdMembership.user_id == user_id,
                    )
                )
            ).scalars().all()

            team_ids = (
                await self._session.execute(
                    select(AdvisorTeamMembership.team_id).where(
                        AdvisorTeamMembership.firm_id == firm_id,
                        AdvisorTeamMembership.user_id == user_id,
                    )
                )
            ).scalars().all()

            hh_advised: py_list[UUID] = []
            plan_advised: py_list[UUID] = []
            if team_ids:
                hh_advised = py_list(
                    (
                        await self._session.execute(
                            select(HouseholdAdvisorAssignment.household_id).where(
                                HouseholdAdvisorAssignment.firm_id == firm_id,
                                HouseholdAdvisorAssignment.team_id.in_(tuple(team_ids)),
                                HouseholdAdvisorAssignment.status == "active",
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                plan_advised = py_list(
                    (
                        await self._session.execute(
                            select(PlanAdvisorAssignment.plan_id).where(
                                PlanAdvisorAssignment.firm_id == firm_id,
                                PlanAdvisorAssignment.team_id.in_(tuple(team_ids)),
                                PlanAdvisorAssignment.status == "active",
                            )
                        )
                    )
                    .scalars()
                    .all()
                )

            plan_sponsor = (
                await self._session.execute(
                    select(PlanSponsorRole.plan_id).where(
                        PlanSponsorRole.firm_id == firm_id,
                        PlanSponsorRole.user_id == user_id,
                    )
                )
            ).scalars().all()

            part_rows: Sequence[Any] = (
                await self._session.execute(
                    select(Participant.id, Participant.plan_id).where(
                        Participant.firm_id == firm_id,
                        Participant.user_id == user_id,
                    )
                )
            ).all()

            groups = (
                await self._session.execute(
                    select(UserRole.user_group).where(
                        UserRole.firm_id == firm_id,
                        UserRole.user_id == user_id,
                        UserRole.is_active.is_(True),
                    )
                )
            ).scalars().all()

            return ResolvedUserScopes(
                authorized_household_ids=frozenset((*hh_direct, *hh_advised)),
                authorized_plan_ids=frozenset((*plan_sponsor, *plan_advised)),
                authorized_participant_ids=frozenset(r[0] for r in part_rows),
                is_firm_wide_compliance="compliance_officer" in roles,
                available_user_groups=frozenset(groups),
            )

    # === Phase 1 Named Queries ===

    async def _household_account_ids(self, *, household_id: UUID) -> py_list[UUID]:
        from nexgile_api.modules.accounts.models import Account
        from nexgile_api.modules.households.models import HouseholdMembership
        from nexgile_api.modules.plans.models import Participant

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id required")
        if not ctx.is_firm_wide_compliance and household_id not in ctx.authorized_household_ids:
            raise PermissionDeniedError("Not authorized for this household")

        agg_part_ids = (
            await self._session.execute(
                select(Participant.id)
                .join(
                    HouseholdMembership,
                    (HouseholdMembership.user_id == Participant.user_id)
                    & (HouseholdMembership.firm_id == Participant.firm_id),
                )
                .where(
                    Participant.firm_id == ctx.firm_id,
                    HouseholdMembership.household_id == household_id,
                    HouseholdMembership.relationship_role.in_(("primary", "spouse")),
                    Participant.allow_household_aggregation.is_(True),
                )
            )
        ).scalars().all()

        acct_ids = (
            await self._session.execute(
                select(Account.id).where(
                    Account.firm_id == ctx.firm_id,
                    or_(
                        Account.household_id == household_id,
                        Account.participant_id.in_(tuple(agg_part_ids)),
                    ),
                )
            )
        ).scalars().all()
        return py_list(acct_ids)

    async def get_net_worth_timeline(self, *, household_id: UUID) -> py_list[NetWorthPoint]:
        """Aggregate historical account_balance_snapshots into net-worth timeline."""
        from nexgile_api.modules.accounts.models import Account, AccountBalanceSnapshot

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id required")

        acct_ids = await self._household_account_ids(household_id=household_id)
        if not acct_ids:
            return []

        rows: Sequence[Any] = (
            await self._session.execute(
                select(
                    AccountBalanceSnapshot.as_of_date,
                    Account.account_category,
                    AccountBalanceSnapshot.market_value,
                )
                .join(
                    Account,
                    (Account.id == AccountBalanceSnapshot.account_id)
                    & (Account.firm_id == AccountBalanceSnapshot.firm_id),
                )
                .where(
                    AccountBalanceSnapshot.firm_id == ctx.firm_id,
                    AccountBalanceSnapshot.account_id.in_(tuple(acct_ids)),
                )
                .order_by(AccountBalanceSnapshot.as_of_date.asc())
            )
        ).all()

        by_date: dict[date, tuple[Decimal, Decimal]] = {}
        for snap_date, category, val in rows:
            dec_val = Decimal(str(val))
            assets, liab = by_date.get(snap_date, (Decimal("0.0000"), Decimal("0.0000")))
            if category == "liability":
                liab += dec_val
            else:
                assets += dec_val
            by_date[snap_date] = (assets, liab)

        return [
            NetWorthPoint(
                as_of_date=snap_d,
                assets_total=asset_val,
                liabilities_total=liab_val,
                net_worth=asset_val + liab_val,
            )
            for snap_d, (asset_val, liab_val) in sorted(by_date.items())
        ]

    async def get_account_holdings_with_instruments(
        self, *, account_id: UUID
    ) -> py_list[HoldingWithInstrument]:
        """Return holdings joined with instrument metadata for an authorized account."""
        from nexgile_api.modules.accounts.models import Account, Holding, Instrument

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id required")

        acct = await self.get(Account, account_id)
        if acct is None:
            raise PermissionDeniedError("Account not found or not authorized")

        rows: Sequence[Any] = (
            await self._session.execute(
                select(Holding, Instrument)
                .join(Instrument, Instrument.id == Holding.instrument_id)
                .where(
                    Holding.firm_id == ctx.firm_id,
                    Holding.account_id == account_id,
                )
            )
        ).all()
        return [
            HoldingWithInstrument(
                id=h.id,
                account_id=h.account_id,
                symbol=inst.symbol,
                instrument_name=inst.name,
                asset_class=inst.asset_class,
                quantity=Decimal(str(h.quantity)),
                market_price=Decimal(str(h.market_price)),
                market_value=Decimal(str(h.market_value)),
                cost_basis_total=Decimal(str(h.cost_basis_total)),
                unrealized_gain=Decimal(str(h.market_value)) - Decimal(str(h.cost_basis_total)),
                as_of_at=h.as_of_at,
            )
            for h, inst in rows
        ]

    async def get_holding_tax_lots(self, *, holding_id: UUID) -> py_list[Any]:
        """Return tax lots for an authorized holding."""
        from nexgile_api.modules.accounts.models import Account, Holding, TaxLot

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id required")

        holding = await self.get(Holding, holding_id)
        if holding is None:
            raise PermissionDeniedError("Holding not found or not authorized")

        acct = await self.get(Account, holding.account_id)
        if acct is None:
            raise PermissionDeniedError("Account not authorized")

        return py_list(
            (
                await self._session.execute(
                    select(TaxLot).where(
                        TaxLot.firm_id == ctx.firm_id,
                        TaxLot.holding_id == holding_id,
                    )
                )
            )
            .scalars()
            .all()
        )

    async def get_goals_with_funding(self, *, household_id: UUID) -> py_list[GoalSummaryRow]:
        """Return household goals with funded amounts calculated from linked accounts."""
        from nexgile_api.modules.accounts.models import Account
        from nexgile_api.modules.goals.models import Goal, GoalAccountLink

        ctx = get_context()
        if ctx.firm_id is None:
            raise TenantContextError("firm_id required")
        if not ctx.is_firm_wide_compliance and household_id not in ctx.authorized_household_ids:
            raise PermissionDeniedError("Not authorized for this household")

        goals = (
            await self._session.execute(
                select(Goal).where(
                    Goal.firm_id == ctx.firm_id,
                    Goal.household_id == household_id,
                )
            )
        ).scalars().all()

        links: Sequence[Any] = (
            await self._session.execute(
                select(GoalAccountLink, Account.market_value)
                .join(
                    Account,
                    (Account.id == GoalAccountLink.account_id)
                    & (Account.firm_id == GoalAccountLink.firm_id),
                )
                .where(GoalAccountLink.firm_id == ctx.firm_id)
            )
        ).all()

        funded_by_goal: dict[UUID, Decimal] = {}
        for link, acct_val in links:
            pct = Decimal(str(link.allocation_pct)) / Decimal("100")
            contrib = Decimal(str(acct_val)) * pct
            funded_by_goal[link.goal_id] = funded_by_goal.get(
                link.goal_id, Decimal("0.0000")
            ) + contrib

        return [
            GoalSummaryRow(
                id=g.id,
                goal_type=g.goal_type,
                name=g.name,
                target_amount=Decimal(str(g.target_amount)),
                funded_amount=funded_by_goal.get(g.id, Decimal("0.0000")),
                target_date=g.target_date,
                priority=g.priority,
            )
            for g in goals
        ]
