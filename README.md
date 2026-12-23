# Nexgile-WealthAgent

Local-first wealth management portal built as a modular monolith (FastAPI + SQLite + APScheduler + React/Vite).

## Prerequisites
- **Python 3.13+** and **[uv](https://docs.astral.sh/uv/)** (`0.11+`)
- **Node.js 24+ / 26 LTS** and **npm** (for `apps/web` in Phase 0B+)

## Setup & Run Commands

### 1. Configure Environment
**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```
**macOS / Linux (bash/zsh):**
```bash
cp .env.example .env
```

### 2. Backend Setup, Migrations & Tests (`apps/api`)
**Windows (PowerShell):**
```powershell
cd apps\api
uv sync --all-extras
uv run alembic upgrade head
uv run pytest
uv run ruff check src
uv run mypy src
```
**macOS / Linux (bash/zsh):**
```bash
cd apps/api
uv sync --all-extras
uv run alembic upgrade head
uv run pytest
uv run ruff check src
uv run mypy src
```

### 3. Run the Backend API (single process with APScheduler + FastAPI BackgroundTasks)
**Windows (PowerShell):**
```powershell
cd apps\api
uv run uvicorn nexgile_api.main:app --reload --host 127.0.0.1 --port 8000
```
**macOS / Linux (bash/zsh):**
```bash
cd apps/api
uv run uvicorn nexgile_api.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. Frontend Setup & Run (`apps/web` — Phase 0B+)
**Windows (PowerShell):**
```powershell
cd apps\web
npm.cmd install
npm.cmd run dev
```
**macOS / Linux (bash/zsh):**
```bash
cd apps/web
npm install
npm run dev
```

## Notes
- SQLite database (`./var/nexgile.db`) and local document storage (`./var/storage`) are excluded from git via `.gitignore`.
- Email and SMS adapters log messages locally using test data.
