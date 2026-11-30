# Backend Runbook & API Reference

## 1. Commands to Run the Backend

### First-Time Setup (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### Apply Database Migrations (Optional / Clean Schema Check)
```powershell
.venv\Scripts\alembic.exe upgrade head
```

### Start FastAPI Backend (Development with Auto-Reload)
```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

### Start FastAPI Backend (Single-Worker Production Mode)
> Note: SQLite WAL + in-process `JobManager` requires a single Uvicorn worker (`workers=1`).
```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

### Verify Backend Health & Docs
- Health Check: `http://127.0.0.1:8000/api/health`
- Swagger / OpenAPI Docs: `http://127.0.0.1:8000/docs`

### Start the Local IDE MCP Server (Stdio JSON-RPC 2.0)
```powershell
.venv\Scripts\python.exe -m core.mcp_server
```

### Run Backend via Docker Compose
```powershell
docker compose up -d --build
docker ps --filter "name=notebooklm-lite"
curl.exe http://127.0.0.1:8000/api/health
```

---

## 2. Environment Configuration (`.env`)

Key variables defined in [core/config.py](../core/config.py) and [.env.example](../.env.example):

| Variable | Default | Notes |
| :--- | :--- | :--- |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Localhost-first binding per `RULES.md` |
| `DEFAULT_LLM_PROVIDER` | `gemini` | `gemini`, `openai`, `anthropic`, `ollama`, or `local` |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | empty | Never commit `.env` |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL_NAME` | `sentence_transformers` / `all-MiniLM-L6-v2` | Dense retrieval embeddings |
| `DATABASE_URL` | `sqlite:///./storage/notebooklm.db` | SQLite WAL persistence |
| `CORS_ORIGINS` | `["http://localhost:5173","http://127.0.0.1:5173"]` | Allowed Vite origins |

---

## 3. Verified Backend API Endpoints (`api/main.py` + `api/routers/`)

All API routes are mounted under `/api`:

### System
- `GET /api/health` — Returns service health, `env`, `default_llm`, and `embedding_provider`.

### Notebooks & Samples (`api/routers/notebooks.py`)
- `GET /api/notebooks/samples` — List starter notebooks.
- `POST /api/notebooks/samples/{sample_id}` — Seed a starter notebook (`201 Created`).
- `GET /api/notebooks` — List notebooks.
- `POST /api/notebooks` — Create a notebook (`201 Created`).
- `GET /api/notebooks/{notebook_id}` — Fetch notebook details.
- `PATCH /api/notebooks/{notebook_id}` — Rename notebook.
- `DELETE /api/notebooks/{notebook_id}` — Delete notebook and associated uploads/vectors.
- `GET /api/notebooks/{notebook_id}/export` — Export notebook, notes, artifacts, and chat transcript as `.zip`.

### Sources & Chunk Inspection (`api/routers/sources.py`)
- `GET /api/notebooks/{notebook_id}/sources` — List sources.
- `POST /api/notebooks/{notebook_id}/sources/upload` — Upload `.pdf`, `.docx`, `.txt`, or `.md` (`defusedxml` + zip-bomb checked, `201 Created`).
- `POST /api/notebooks/{notebook_id}/sources/paste` — Ingest pasted text (`201 Created`).
- `POST /api/notebooks/{notebook_id}/sources/url` — Fetch web article with SSRF/redirect guards (`201 Created`).
- `POST /api/notebooks/{notebook_id}/sources/youtube` — Import YouTube transcript (`201 Created`).
- `PATCH /api/notebooks/{notebook_id}/sources/{source_id}` & `/toggle` — Toggle `is_active` scoping.
- `GET /api/notebooks/{notebook_id}/sources/{source_id}/chunks` — Inspect indexed chunks.
- `DELETE /api/notebooks/{notebook_id}/sources/{source_id}` — Remove source, file, Chroma vectors, and FTS5 entries.

### Grounded Chat (`api/routers/chat.py`)
- `GET /api/notebooks/{notebook_id}/chat/threads` — List threads and persisted messages.
- `POST /api/notebooks/{notebook_id}/chat/stream` — SSE stream (`sources`, `token`, `verification`, `done`) backed by Hybrid RRF + FlashRank + `CitationVerifier` (`30/min`).

### Notes (`api/routers/notes.py`)
- `GET /api/notebooks/{notebook_id}/notes` — List notes.
- `POST /api/notebooks/{notebook_id}/notes` — Create note (`201 Created`).
- `PATCH /api/notebooks/{notebook_id}/notes/{note_id}` — Update note.
- `DELETE /api/notebooks/{notebook_id}/notes/{note_id}` — Delete note (`204 No Content`).
- `POST /api/notebooks/{notebook_id}/notes/synthesize` — Synthesize notes into a unified note (`201 Created`).

### Studio Artifacts & Audio (`api/routers/studio.py`, `api/routers/audio.py`)
- `GET /api/notebooks/{notebook_id}/studio` — List studio artifacts.
- `POST /api/notebooks/{notebook_id}/studio/generate` — Generate `study_guide`, `faq`, `briefing`, `timeline`, `flashcards`, `quiz`, `lesson_plan`, or `exam_handout` (`20/min`).
- `DELETE /api/notebooks/{notebook_id}/studio/{artifact_id}` — Delete artifact.
- `POST /api/notebooks/{notebook_id}/audio/generate` — Generate two-host podcast dialogue & Edge-TTS `.mp3` (`10/min`).
- `GET /api/audio/stream/{filename}` — Stream `.mp3` with HTTP `206 Partial Content` and `416` range handling.

### Background Jobs & Settings (`api/routers/jobs.py`, `api/routers/settings.py`)
- `GET /api/jobs/{job_id}` / `POST /api/jobs/{job_id}/cancel` / `GET /api/notebooks/{notebook_id}/jobs`
- `GET /api/settings` / `POST /api/settings` (`10/min`, redacted key status + atomic `.env` lock)
