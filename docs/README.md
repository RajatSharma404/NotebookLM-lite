# NotebookLM-lite Documentation

Central technical documentation for running, developing, testing, and shipping **NotebookLM-lite**.

## Documentation Index

| Document | Contents |
| :--- | :--- |
| [BACKEND.md](./BACKEND.md) | Commands to run the FastAPI backend, Alembic migrations, MCP server, Docker Compose, and full REST/SSE endpoint reference |
| [CICD.md](./CICD.md) | GitHub Actions CI/CD workflow (`.github/workflows/ci.yml`) and repo-local pre-push constraint gate (`.githooks/pre-push`) |
| [../ARCHITECTURE.md](../ARCHITECTURE.md) | Core hybrid RAG, ingestion, grounding verifier, and storage architecture |
| [../RULES.md](../RULES.md) | Coding, security, grounding, audio synthesis, and testing invariants |
| [../README.md](../README.md) | High-level feature overview and project layout |

---

## Quick Start Commands

### 1. Run Backend Locally (Windows PowerShell)
```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Run Frontend Dev Server (Separate Terminal)
```powershell
cd frontend
npm run dev
```
Open `http://127.0.0.1:5173`. API requests to `/api/*` are proxied automatically to `http://127.0.0.1:8000`.

### 3. Run Full Stack with Docker Compose
```powershell
docker compose up -d --build
```
Open `http://127.0.0.1:8000`.
