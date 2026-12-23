"""SQLite-backed background job service using ScopedRepository."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from nexgile_api.core.context import context_scope, get_context
from nexgile_api.core.errors import NotFoundError, TenantContextError, ValidationError
from nexgile_api.core.repository import ScopedRepository
from nexgile_api.modules.jobs.models import BackgroundJob

JobHandler = Callable[[ScopedRepository, dict[str, Any]], Awaitable[None]]
_JOB_REGISTRY: dict[str, JobHandler] = {}


def register_job_handler(job_type: str, handler: JobHandler) -> None:
    """Register an async handler for a background job type."""
    _JOB_REGISTRY[job_type] = handler


async def enqueue_job(
    repo: ScopedRepository,
    *,
    job_type: str,
    payload: dict[str, Any] | None = None,
) -> BackgroundJob:
    """Persist a pending job in SQLite with current firm_id and user_id context."""
    ctx = get_context()
    if ctx.firm_id is None or ctx.user_id is None:
        raise TenantContextError("enqueue_job requires firm_id and user_id in ExecutionContext")

    job = BackgroundJob(
        firm_id=ctx.firm_id,
        user_id=ctx.user_id,
        job_type=job_type,
        status="pending",
        payload=payload or {},
        attempts=0,
    )
    repo.add(job)
    await repo.flush()
    return job


async def execute_job(repo: ScopedRepository, *, job_id: UUID) -> BackgroundJob:
    """Execute a persisted job inside its stored firm_id and user_id context."""
    ctx = get_context()
    if ctx.firm_id is None:
        raise TenantContextError("execute_job requires firm_id in ExecutionContext")

    job = await repo.get(BackgroundJob, job_id)
    if job is None:
        raise NotFoundError(f"Job {job_id} not found")

    handler = _JOB_REGISTRY.get(job.job_type)
    if handler is None:
        raise ValidationError(f"No handler registered for job_type={job.job_type}")

    await repo.update(
        job,
        status="running",
        attempts=job.attempts + 1,
        started_at=datetime.now(UTC),
        error_message=None,
    )

    try:
        with context_scope(
            firm_id=job.firm_id,
            user_id=job.user_id,
            roles=ctx.roles,
            request_id=f"job:{job.id}",
        ):
            await handler(repo, job.payload)
        await repo.update(job, status="completed", finished_at=datetime.now(UTC))
    except Exception as exc:
        await repo.update(
            job,
            status="failed",
            error_message=str(exc)[:2000],
            finished_at=datetime.now(UTC),
        )

    return job
