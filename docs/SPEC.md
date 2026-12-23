# Nexgile-WealthAgent — Architecture & Product Specification

## 1. Product Goal
One secure digital experience for individual clients, retirement-plan sponsors and participants, and advisory teams, covering portfolios, planning, tax optimization, fiduciary oversight, communication, and reporting. Domain: US-based (401(k)-style plans, Form 5500, RMDs, DOL/IRS).

## 2. Local-First Tech Stack (Updated Baseline)
Everything runs locally with **only Frontend, Backend, and SQLite** (no Docker, Redis, Celery, SeaweedFS, or Mailpit):

- **Backend (`apps/api`)**: Python 3.13+, FastAPI, Pydantic v2, SQLAlchemy 2 (async via `aiosqlite`), Alembic, SQLite (`PRAGMA foreign_keys = ON`), APScheduler (scheduled jobs) + FastAPI `BackgroundTasks` (short jobs) inside one API process, `pytest`, `Ruff`, `mypy`, `uv`.
- **Job Tracking**: Background and scheduled jobs persist status (`pending`, `running`, `completed`, `failed`, `interrupted`), attempts, and `firm_id` / `user_id` context in SQLite (`background_jobs`) so failed or interrupted jobs can be inspected and retried.
- **Cache & Rate Limiting**: In-memory rate limiter and temporary cache.
- **Document Storage**: Local filesystem directory outside the web root (`./var/storage`), behind `StorageAdapter` (`LocalStorageAdapter`), with version & retention metadata tracked in SQLite and permission checks enforced on every download.
- **Notifications (Email / SMS)**: Behind adapter interfaces (`EmailAdapter`, `SMSAdapter`) writing to local structured logs with test data.
- **Web (`apps/web`)**: React, TypeScript (strict), Vite, Tailwind CSS, shadcn/ui (Radix), TanStack Router/Query/Table, ECharts, React Hook Form + Zod, Motion, generated OpenAPI client, Vitest, Testing Library, Playwright.
- **Mobile (`apps/mobile`)**: React Native with Expo (last phase), sharing types and API client.

## 3. Architecture & Modules
Modular monolith in `apps/api/src/nexgile_api/modules/`:
- Core Phase 0 modules: `identity`, `households`, `plans`, `advisor`, `approvals`, `configs`, `audit`, `jobs`, `documents` (storage metadata & access control).
- Phase 1+ modules: `accounts`, `portfolio`, `goals`, `tax`, `estate`, `philanthropy`, `participants`, `trading`, `messaging`, `notifications`, `reports`, `integrations`.
- Each module owns `router.py`, `service.py`, `repository.py`, `models.py`, `schemas.py`, and `tests/`. Modules communicate through service interfaces, never each other's tables directly.

## 4. Cross-Cutting Invariants
- **SQLite Isolation Notice**: In this local development build, tenant and relationship isolation is **application-level only** (enforced by `ScopedRepository`, `MODEL_POLICIES`, and SQLAlchemy session hooks). **This build uses test data only; PostgreSQL with native Row-Level Security (RLS) is required before storing real client data.**
- **Multi-Tenant `firm_id` Isolation**: All tenant-owned tables include `firm_id` and composite foreign keys `(firm_id, id)` so a row can never reference another firm's record.
- **Fail-Closed Context Enforcement**: Every DB session requires `firm_id` (and user/role context for scoped queries) via `ContextVar` + SQLAlchemy execution guard; reused/pooled sessions without context fail closed and return no rows.
- **Money & Currency**: `Decimal` / `NUMERIC` only, never `float`, serialized as strings in JSON. Phase 0–1 restricted to `'USD'` via `CHECK (currency = 'USD')`.
- **Liability Sign Convention**: Assets normally positive (overdrafts allowed); liabilities (`credit`, `mortgage`) normally negative (credit balances allowed). Net worth = `SUM(market_value)`.
- **Self-Approval Ban & Immutability**: Enforced in service layer and SQLite triggers (`approval_decisions.approver_id != approvals.requester_id`; `approvals.requester_id` immutable).
- **Participant Household Aggregation**: `participants.allow_household_aggregation` defaults to `false` (`NEEDS_EXPERT_REVIEW`). Plan assignment alone never exposes a participant's account in Household 360.
- **Effective-Dated Config**: Financial, tax, regulatory, and unverified security thresholds live in `effective_dated_configs` with `review_status` (`VERIFIED` | `NEEDS_EXPERT_REVIEW`).
