"""Document storage service with versioning, retention tracking, and permission checks."""

from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexgile_api.adapters.storage import StorageAdapter
from nexgile_api.core.context import get_context
from nexgile_api.core.errors import NotFoundError, PermissionDeniedError, TenantContextError
from nexgile_api.modules.audit.service import record_audit_event
from nexgile_api.modules.documents.models import DocumentObject, DocumentVersion
from nexgile_api.modules.households.models import HouseholdMembership
from nexgile_api.modules.plans.models import PlanSponsorRole


async def _assert_document_access(session: AsyncSession, doc: DocumentObject) -> None:
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("firm_id and user_id context required")

    if doc.firm_id != ctx.firm_id:
        raise PermissionDeniedError("Cross-firm document access denied")

    if "compliance_officer" in ctx.roles:
        return

    if doc.created_by == ctx.user_id:
        return

    if doc.household_id is not None:
        hm = (
            await session.execute(
                select(HouseholdMembership).where(
                    HouseholdMembership.firm_id == ctx.firm_id,
                    HouseholdMembership.household_id == doc.household_id,
                    HouseholdMembership.user_id == ctx.user_id,
                )
            )
        ).scalar_one_or_none()
        if hm is not None:
            return

    if doc.plan_id is not None:
        psr = (
            await session.execute(
                select(PlanSponsorRole).where(
                    PlanSponsorRole.firm_id == ctx.firm_id,
                    PlanSponsorRole.plan_id == doc.plan_id,
                    PlanSponsorRole.user_id == ctx.user_id,
                )
            )
        ).scalar_one_or_none()
        if psr is not None:
            return

    raise PermissionDeniedError("User lacks permission for this document")


async def create_document_with_version(
    session: AsyncSession,
    storage: StorageAdapter,
    *,
    title: str,
    filename: str,
    content_type: str,
    data: bytes,
    category: str = "general",
    household_id: UUID | None = None,
    plan_id: UUID | None = None,
    retention_until: date | None = None,
) -> tuple[DocumentObject, DocumentVersion]:
    """Create a document and store version 1 via StorageAdapter."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("firm_id and user_id context required")

    doc = DocumentObject(
        firm_id=ctx.firm_id,
        title=title,
        category=category,
        household_id=household_id,
        plan_id=plan_id,
        retention_until=retention_until,
        created_by=ctx.user_id,
    )
    session.add(doc)
    await session.flush()

    stored = storage.put_bytes(
        firm_id=ctx.firm_id,
        document_id=doc.id,
        version=1,
        filename=filename,
        data=data,
    )
    ver = DocumentVersion(
        firm_id=ctx.firm_id,
        document_id=doc.id,
        version_number=1,
        filename=filename,
        content_type=content_type,
        storage_key=stored.storage_key,
        sha256=stored.sha256,
        size_bytes=stored.size_bytes,
        uploaded_by=ctx.user_id,
    )
    session.add(ver)
    await session.flush()

    await record_audit_event(
        session,
        action="document.uploaded",
        target_type="document_object",
        target_id=doc.id,
        household_id=household_id,
        plan_id=plan_id,
        after_state={"version": 1, "sha256": stored.sha256},
    )
    return doc, ver


async def add_document_version(
    session: AsyncSession,
    storage: StorageAdapter,
    *,
    document_id: UUID,
    filename: str,
    content_type: str,
    data: bytes,
) -> DocumentVersion:
    """Upload a new version of an existing document."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("firm_id and user_id context required")

    doc = (
        await session.execute(
            select(DocumentObject).where(
                DocumentObject.firm_id == ctx.firm_id,
                DocumentObject.id == document_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found")

    await _assert_document_access(session, doc)

    max_ver = (
        await session.execute(
            select(func.coalesce(func.max(DocumentVersion.version_number), 0)).where(
                DocumentVersion.firm_id == ctx.firm_id,
                DocumentVersion.document_id == doc.id,
            )
        )
    ).scalar_one()
    next_version = int(max_ver) + 1

    stored = storage.put_bytes(
        firm_id=ctx.firm_id,
        document_id=doc.id,
        version=next_version,
        filename=filename,
        data=data,
    )
    ver = DocumentVersion(
        firm_id=ctx.firm_id,
        document_id=doc.id,
        version_number=next_version,
        filename=filename,
        content_type=content_type,
        storage_key=stored.storage_key,
        sha256=stored.sha256,
        size_bytes=stored.size_bytes,
        uploaded_by=ctx.user_id,
    )
    session.add(ver)
    await session.flush()
    return ver


async def download_document_version(
    session: AsyncSession,
    storage: StorageAdapter,
    *,
    document_id: UUID,
    version_number: int,
) -> tuple[DocumentVersion, bytes]:
    """Verify permission on every download, then return version metadata and bytes."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("firm_id and user_id context required")

    doc = (
        await session.execute(
            select(DocumentObject).where(
                DocumentObject.firm_id == ctx.firm_id,
                DocumentObject.id == document_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found")

    await _assert_document_access(session, doc)

    ver = (
        await session.execute(
            select(DocumentVersion).where(
                DocumentVersion.firm_id == ctx.firm_id,
                DocumentVersion.document_id == doc.id,
                DocumentVersion.version_number == version_number,
            )
        )
    ).scalar_one_or_none()
    if ver is None:
        raise NotFoundError("Document version not found")

    content = storage.get_bytes(ver.storage_key)
    return ver, content
