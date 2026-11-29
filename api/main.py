import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.responses import FileResponse

from api.routers.audio import router as audio_router
from api.routers.chat import router as chat_router

# Routers
from api.routers.jobs import router as jobs_router
from api.routers.notebooks import router as notebooks_router
from api.routers.notes import router as notes_router
from api.routers.settings import router as settings_router
from api.routers.sources import router as sources_router
from api.routers.studio import router as studio_router
from core.config import settings
from core.database import SessionLocal, init_db
from core.jobs import job_manager
from core.models import Notebook
from core.rate_limit import limiter
from core.telemetry import logger, request_id_ctx, setup_telemetry


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Setup structured JSON logging
    setup_telemetry()
    logger.info("Initializing NotebookLM-lite backend...")

    # Single-worker architecture check
    # Multiple uvicorn workers would cause race conditions on in-process queues and SQLite locks
    workers_env = os.environ.get("WEB_CONCURRENCY") or os.environ.get("UVICORN_WORKERS")
    if workers_env and int(workers_env) > 1:
        logger.warning(
            f"WARNING: Multiple workers detected ({workers_env}). "
            "NotebookLM-lite is architected as a local-first single-process application. "
            "Running multiple workers may cause SQLite database lock contention and job queue fragmentation."
        )

    # Initialize SQLite database schema
    init_db()

    # Recover any interrupted jobs from previous server run
    await job_manager.startup_recovery()

    # Seed default notebook if empty
    db = SessionLocal()
    try:
        count = db.query(Notebook).count()
        if count == 0:
            default_nb = Notebook(title="My Research Notebook")
            db.add(default_nb)
            db.commit()
    finally:
        db.close()

    yield
    logger.info("Shutting down NotebookLM-lite backend...")


app = FastAPI(
    title="NotebookLM-lite API",
    description="Grounded AI Research Assistant with Verifiable Citations and Studio Artifacts",
    version="1.0.0",
    lifespan=lifespan
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Request ID Tracing Middleware
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:10]}"
    token = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_ctx.reset(token)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Mount Routers
app.include_router(jobs_router, prefix="/api")
app.include_router(notebooks_router, prefix="/api")
app.include_router(sources_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(notes_router, prefix="/api")
app.include_router(studio_router, prefix="/api")
app.include_router(audio_router, prefix="/api")
app.include_router(settings_router, prefix="/api")

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "NotebookLM-lite",
        "env": settings.APP_ENV,
        "default_llm": settings.DEFAULT_LLM_PROVIDER,
        "embedding_provider": settings.EMBEDDING_PROVIDER
    }

# Production SPA serving: serve built Vite assets and index.html if frontend/dist exists
dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if dist_dir.exists():
    assets_dir = dist_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_app(full_path: str, request: Request):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not Found")
        dist_dir_resolved = dist_dir.resolve()
        if full_path:
            try:
                target_file = (dist_dir_resolved / full_path).resolve()
            except (ValueError, OSError):
                raise HTTPException(status_code=404, detail="Not Found")
            if not target_file.is_relative_to(dist_dir_resolved):
                raise HTTPException(status_code=403, detail="Forbidden")
            if target_file.is_file():
                return FileResponse(target_file)
        # Serve index.html for root or browser page navigations accepting HTML
        accept_header = request.headers.get("accept", "")
        index_file = dist_dir_resolved / "index.html"
        if ("text/html" in accept_header or not full_path) and index_file.is_file():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="Not Found")
