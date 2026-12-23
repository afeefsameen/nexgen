"""Permission-filtered global search API router."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.accounts.models import Account
from nexgile_api.modules.approvals.models import Approval
from nexgile_api.modules.documents.models import DocumentObject
from nexgile_api.modules.households.models import Household
from nexgile_api.modules.plans.models import Plan

router = APIRouter(prefix="/api/v1/search", tags=["search"])


class SearchResultItem(BaseModel):
    kind: str
    id: str
    title: str
    subtitle: str


@router.get("", response_model=list[SearchResultItem])
async def global_search(
    q: str = "",
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[SearchResultItem]:
    """Search across authorized households, accounts, plans, documents, and approvals."""
    _, repo = auth
    term = q.strip().lower()
    results: list[SearchResultItem] = []

    for hh in await repo.list(Household, limit=25):
        if not term or term in hh.name.lower():
            results.append(
                SearchResultItem(kind="household", id=str(hh.id), title=hh.name, subtitle=hh.tier)
            )
    for acct in await repo.list(Account, limit=25):
        if not term or term in acct.name.lower() or term in acct.account_type.lower():
            results.append(
                SearchResultItem(
                    kind="account",
                    id=str(acct.id),
                    title=acct.name,
                    subtitle=f"{acct.account_type} • {acct.account_mask}",
                )
            )
    for plan in await repo.list(Plan, limit=25):
        if not term or term in plan.plan_name.lower():
            results.append(
                SearchResultItem(
                    kind="plan", id=str(plan.id), title=plan.plan_name, subtitle=plan.plan_type
                )
            )
    for doc in await repo.list(DocumentObject, limit=25):
        if not term or term in doc.title.lower():
            results.append(
                SearchResultItem(
                    kind="document", id=str(doc.id), title=doc.title, subtitle=doc.category
                )
            )
    for appr in await repo.list(Approval, limit=25):
        if not term or term in appr.workflow_type.lower():
            results.append(
                SearchResultItem(
                    kind="approval",
                    id=str(appr.id),
                    title=f"{appr.workflow_type} ({appr.status})",
                    subtitle=appr.target_type,
                )
            )
    return results[:25]
