---
name: docker-runtime-ops
description: >-
  Use this skill when building, starting, troubleshooting, or verifying the
  NotebookLM-lite Docker container and Compose stack, especially when the
  container fails to start or stays in a Restarting state.
---

# Docker Runtime & Container Troubleshooting

## Steps
1. **Inspect container state and logs**:
   - Run `docker ps -a` to check whether a container (such as `notebooklm-lite`) is `Restarting`, `Exited`, or `Up (healthy)`.
   - Run `docker logs --tail 100 notebooklm-lite` to capture the exact Python/Uvicorn startup traceback.
2. **Verify Python async & runtime dependencies (`requirements.txt` & `Dockerfile`)**:
   - `core/database.py` uses `sqlalchemy.ext.asyncio` + `aiosqlite`, which requires `greenlet`. Ensure `requirements.txt` uses `sqlalchemy[asyncio]>=2.0.35` (or explicitly includes `greenlet`).
   - In `Dockerfile`, install CPU-only `torch` (`--index-url https://download.pytorch.org/whl/cpu`) before `-r requirements.txt` so `sentence-transformers` does not pull multi-gigabyte CUDA/NVIDIA wheels and exhaust WSL2 memory.
   - Verify all imports required at startup by `api/main.py` are present in `requirements.txt` and installed in `Dockerfile` (`/opt/venv`).
3. **Check Dockerfile & Compose configuration**:
   - Run `docker compose config` to confirm valid YAML, env interpolation, single non-overlapping `/app/storage` volume, `127.0.0.1:8000:8000` port mapping, and matching `healthcheck` (`http://127.0.0.1:8000/api/health`).
4. **Rebuild and recreate container cleanly**:
   - If an older standalone or stale container named `notebooklm-lite` conflicts, remove it (`docker rm -f notebooklm-lite`).
   - Run `docker compose up -d --build` and wait for healthcheck readiness.
5. **Verify live runtime health**:
   - Confirm `docker ps` shows `Up ... (healthy)`.
   - Confirm `curl.exe -s http://127.0.0.1:8000/api/health` (or `Invoke-RestMethod`) returns HTTP `200` and `docker logs --tail 30 notebooklm-lite` has no tracebacks.
