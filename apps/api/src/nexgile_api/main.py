"""FastAPI application entry point with APScheduler, CORS, and Phase 0B routers."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from nexgile_api.core.cache import InMemoryRateLimiter
from nexgile_api.core.config import get_settings
from nexgile_api.core.db import get_engine, mark_interrupted_jobs
from nexgile_api.core.errors import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    TenantContextError,
    ValidationError,
)
from nexgile_api.modules.accounts.router import router as accounts_router
from nexgile_api.modules.advisor.router import router as advisor_router
from nexgile_api.modules.approvals.router import router as approvals_router
from nexgile_api.modules.audit.router import router as audit_router
from nexgile_api.modules.configs.router import router as configs_router
from nexgile_api.modules.documents.router import router as documents_router
from nexgile_api.modules.goals.router import router as goals_router
from nexgile_api.modules.households.router import router as households_router
from nexgile_api.modules.identity.router import router as auth_router
from nexgile_api.modules.jobs.router import router as jobs_router
from nexgile_api.modules.plans.router import router as plans_router
from nexgile_api.modules.portfolio.router import router as portfolio_router
from nexgile_api.modules.search.router import router as search_router
from nexgile_api.modules.tax.router import router as tax_router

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def in_memory_rate_limit_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Apply in-memory sliding-window rate limiting per client IP."""
    client_host = request.client.host if request.client else "unknown"
    if not rate_limiter.allow(client_host):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
    return await call_next(request)


@app.exception_handler(TenantContextError)
async def _handle_tenant_err(_req: Request, exc: TenantContextError) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": str(exc)})


@app.exception_handler(PermissionDeniedError)
async def _handle_perm_err(_req: Request, exc: PermissionDeniedError) -> JSONResponse:
    return JSONResponse(status_code=403, content={"detail": str(exc)})


@app.exception_handler(NotFoundError)
async def _handle_not_found(_req: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(ValidationError)
async def _handle_validation(_req: Request, exc: ValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(ConflictError)
async def _handle_conflict(_req: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


app.include_router(auth_router)
app.include_router(households_router)
app.include_router(plans_router)
app.include_router(accounts_router)
app.include_router(portfolio_router)
app.include_router(goals_router)
app.include_router(documents_router)
app.include_router(search_router)
app.include_router(advisor_router)
app.include_router(tax_router)
app.include_router(approvals_router)
app.include_router(audit_router)
app.include_router(configs_router)
app.include_router(jobs_router)


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    """Basic readiness endpoint."""
    return {"status": "ok", "database": "sqlite", "scheduler": "running"}
