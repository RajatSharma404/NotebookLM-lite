---
name: repo-verification
description: >-
  Use this skill before concluding any multi-file fix to verify backend pytest,
  ruff linting, frontend tests/build, Docker Compose validation, and clean test
  isolation of storage/ and .env.
---

# Repository Verification Checklist

## Steps
1. **Backend Tests**: Run `.venv\Scripts\python.exe -m pytest -v` and confirm 0 failures and 0 unintended skips.
2. **Backend Linter**: Run `.venv\Scripts\ruff.exe check .` and confirm `All checks passed!`.
3. **Frontend Checks** (inside `frontend/`): Run `npm test -- --run`, `npx tsc --noEmit`, and `npm run build`.
4. **Docker Config**: Run `docker compose config` (and `docker ps` / `/api/health` when container changes are made).
5. **Isolation Check**: Verify `storage/` only contains `.gitkeep` placeholders and `storage/models/ms-marco-TinyBERT-L-2-v2/` (no leftover test DBs/uploads) and `.env` was not mutated by tests.
