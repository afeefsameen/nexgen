"""Documents vault API router (local storage outside web root + per-download auth)."""

from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from nexgile_api.adapters.storage import LocalStorageAdapter
from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.config import get_settings
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.documents.models import DocumentObject
from nexgile_api.modules.documents.service import (
    create_document_with_version,
    download_document_version,
)

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


def _get_storage() -> LocalStorageAdapter:
    return LocalStorageAdapter(get_settings().storage_root)


class DocumentOut(BaseModel):
    id: UUID
    title: str
    category: str
    household_id: UUID | None
    plan_id: UUID | None


class UploadDocumentRequest(BaseModel):
    title: str
    filename: str
    category: str = "general"
    content_text: str
    household_id: UUID | None = None
    plan_id: UUID | None = None


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[DocumentOut]:
    """List documents within current household/plan scope."""
    _, repo = auth
    docs = await repo.list(DocumentObject)
    return [
        DocumentOut(
            id=d.id,
            title=d.title,
            category=d.category,
            household_id=d.household_id,
            plan_id=d.plan_id,
        )
        for d in docs
    ]


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    payload: UploadDocumentRequest,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> DocumentOut:
    """Upload a new document version to local storage."""
    _, repo = auth
    doc, _ = await create_document_with_version(
        repo,
        _get_storage(),
        title=payload.title,
        filename=payload.filename,
        content_type="text/plain",
        data=payload.content_text.encode("utf-8"),
        category=payload.category,
        household_id=payload.household_id,
        plan_id=payload.plan_id,
    )
    out = DocumentOut(
        id=doc.id,
        title=doc.title,
        category=doc.category,
        household_id=doc.household_id,
        plan_id=doc.plan_id,
    )
    await repo.commit()
    return out


@router.get("/{document_id}/versions/{version_number}/download")
async def download_document(
    document_id: UUID,
    version_number: int,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> Response:
    """Download a document version after verifying permissions."""
    _, repo = auth
    ver, data = await download_document_version(
        repo,
        _get_storage(),
        document_id=document_id,
        version_number=version_number,
    )
    return Response(
        content=data,
        media_type=ver.content_type,
        headers={"Content-Disposition": f'attachment; filename="{ver.filename}"'},
    )
