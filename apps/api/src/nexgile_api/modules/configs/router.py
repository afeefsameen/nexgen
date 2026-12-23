"""Effective-dated configuration API router."""

from datetime import date
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.configs.models import EffectiveDatedConfig

router = APIRouter(prefix="/api/v1/configs", tags=["configs"])


class ConfigOut(BaseModel):
    id: UUID
    namespace: str
    config_key: str
    config_value: dict[str, Any]
    effective_from: date
    effective_to: date | None
    review_status: str
    source_citation: str | None


@router.get("", response_model=list[ConfigOut])
async def list_configs(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[ConfigOut]:
    """List effective-dated configurations for the firm."""
    _, repo = auth
    items = await repo.list(EffectiveDatedConfig)
    return [
        ConfigOut(
            id=c.id,
            namespace=c.namespace,
            config_key=c.config_key,
            config_value=c.config_value,
            effective_from=c.effective_from,
            effective_to=c.effective_to,
            review_status=c.review_status,
            source_citation=c.source_citation,
        )
        for c in items
    ]
