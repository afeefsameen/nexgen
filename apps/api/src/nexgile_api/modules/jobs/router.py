"""Background jobs status and retry API router."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel

from nexgile_api.core.auth_dep import get_authenticated_context
from nexgile_api.core.context import ExecutionContext
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.jobs.models import BackgroundJob
from nexgile_api.modules.jobs.service import execute_job

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


class JobOut(BaseModel):
    id: UUID
    job_type: str
    status: str
    attempts: int
    error_message: str | None
    created_at: datetime


@router.get("", response_model=list[JobOut])
async def list_jobs(
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> list[JobOut]:
    """List background jobs for the current firm."""
    _, repo = auth
    jobs = await repo.list(BackgroundJob, limit=50)
    return [
        JobOut(
            id=j.id,
            job_type=j.job_type,
            status=j.status,
            attempts=j.attempts,
            error_message=j.error_message,
            created_at=j.created_at,
        )
        for j in jobs
    ]


@router.post("/{job_id}/retry", response_model=JobOut)
async def retry_job(
    job_id: UUID,
    _background_tasks: BackgroundTasks,
    auth: tuple[ExecutionContext, ScopedRepository] = Depends(get_authenticated_context),  # noqa: B008
) -> JobOut:
    """Retry a failed or interrupted background job."""
    _, repo = auth
    job = await execute_job(repo, job_id=job_id)
    await repo.commit()
    return JobOut(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        attempts=job.attempts,
        error_message=job.error_message,
        created_at=job.created_at,
    )
