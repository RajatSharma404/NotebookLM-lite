# NotebookLM-lite Agent Guidelines (`AGENTS.md`)

Follow [RULES.md](./RULES.md) and [ARCHITECTURE.md](./ARCHITECTURE.md) for all changes in this repository.

## Workspace Skills (`.agents/skills/`)
Read and follow the relevant skill before working on its domain:
- `docker-runtime-ops` (`.agents/skills/docker-runtime-ops/SKILL.md`) — Docker build, container startup diagnostics, dependency checks, and `/api/health` verification.
- `frontend-vite-pwa` (`.agents/skills/frontend-vite-pwa/SKILL.md`) — Vite HMR/proxy config, PWA Service Worker dev/prod isolation, blank-screen prevention, and frontend build/test verification.
- `repo-verification` (`.agents/skills/repo-verification/SKILL.md`) — Full backend `pytest`, `ruff`, frontend Vitest/`tsc`/build, and storage/`.env` isolation checks.

## Subagent Ownership Boundaries
- **Ingestion & DB**: `core/ingest/`, `core/database.py`, `core/models.py`, `alembic/`, `core/security/`
- **RAG & Evals**: `core/rag/`, `tests/evals/`
- **Backend API, Studio & Audio**: `api/`, `core/studio/`, `core/audio/`, `core/jobs/`, `core/prompts/`, `core/mcp_server.py`, `core/schemas.py`, `core/config.py`, `core/rate_limit.py`, `core/telemetry.py`
- **Frontend & Extension**: `frontend/src/`, `frontend/public/`, `frontend/index.html`, `frontend/vite.config.ts`, `extension/`
- **QA & Infra**: `tests/`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `requirements.txt`
