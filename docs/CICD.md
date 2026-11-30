# CI/CD Pipeline & Pre-Push Constraints

This repository enforces quality, security, and contract checks **strictly scoped to this repository** at two stages:

---

## 1. Local Pre-Push Constraint Gate (`.githooks/pre-push`)

Enabled locally for this repository only via:
```powershell
git config --local core.hooksPath .githooks
```

Every `git push` runs [scripts/pre_push_check.py](../scripts/pre_push_check.py) and **blocks pushing** if any constraint fails:

1. **No Secrets or Tracked `.env` Files**: Fails if `.env` (other than `.env.example`) is tracked or if tracked files contain provider API key patterns (`AIza...`, `sk-ant-...`, `sk-proj-...`).
2. **No Forbidden or Oversized Tracked Files**: Blocks tracked files under `JOB/`, runtime files under `storage/` (except `.gitkeep`), or any tracked file larger than `5 MB`.
3. **Zero Explicit `any` in Production Frontend Code**: Scans `frontend/src/**/*.{ts,tsx}` (excluding `frontend/src/test/`) for `: any`, `as any`, or `<any>`.
4. **Backend Lint**: Runs `ruff check .`.
5. **Backend Test Suite**: Runs `pytest -q` (unit, contract, OpenAPI breaking-change guard, security/XXE/SSRF/injection tests, and golden RAG evals).
6. **Fresh-DB Migration Check**: Runs `alembic upgrade head` and `alembic downgrade base` against a temporary disposable SQLite database.
7. **Frontend Typecheck, Tests & Build**: Runs `npm run typecheck`, `npm test`, and `npm run build` in `frontend/`.
8. **Extension & Docker Validation**: Validates `extension/manifest.json` JSON syntax, `node --check extension/popup/popup.js`, and `docker compose config --quiet` (when `docker` CLI is installed).

---

## 2. GitHub Actions CI/CD (`.github/workflows/ci.yml`)

Triggered automatically on `push` (`main`), `pull_request` (`main`), and manual `workflow_dispatch`:

- **`repo-constraints`**: Enforces git hygiene, 5 MB file limit, and secret pattern scan.
- **`backend-qa`**: Python `3.12` + CPU PyTorch, `ruff check .`, temporary-DB `alembic upgrade head`/`downgrade base`, and `pytest -v`.
- **`frontend-extension-qa`**: Node `22`, `npm ci`, zero production `any` check, `npm run typecheck`, `npm test`, `npm run build`, and Chrome extension validation.
- **`docker-cd-verify`**: Runs after both QA jobs pass; validates `docker compose config --quiet` and builds `Dockerfile` end-to-end.
