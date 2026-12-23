"""FastAPI application entry point with APScheduler and in-memory rate limiting."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from nexgile_api.core.cache import InMemoryRateLimiter
from nexgile_api.core.config import get_settings
from nexgile_api.core.db import get_engine
from nexgile_api.modules.jobs.service import mark_interrupted_jobs

settings = get_settings()
rate_limiter = InMemoryRateLimiter(
    max_requests=settings.rate_limit_max_requests,
    window_seconds=settings.rate_limit_window_seconds,
)
scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage APScheduler and interrupted job recovery."""
    await mark_interrupted_jobs(get_engine())

    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def in_memory_rate_limit_middleware(
    request: Request,
    call_next: object,
) -> Response:
    """Apply in-memory sliding-window rate limiting per client IP."""
    client_host = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(client_host):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    response: Response = await call_next(request)  # type: ignore[operator]
    return response


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    """Basic readiness endpoint."""
    return {"status": "ok", "database": "sqlite", "scheduler": "running"}
