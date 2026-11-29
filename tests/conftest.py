import os
import shutil
import tempfile
from collections.abc import AsyncGenerator, Generator
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Isolate storage, database, and provider settings BEFORE importing app/core modules
# so import-time singletons (settings, engine, async_engine, chroma_store) never touch
# repo-root storage/ or .env.
_SESSION_TEMP_DIR = Path(tempfile.mkdtemp(prefix="notebooklm_test_"))
_TEST_STORAGE_DIR = _SESSION_TEMP_DIR / "storage"
(_TEST_STORAGE_DIR / "uploads").mkdir(parents=True, exist_ok=True)
(_TEST_STORAGE_DIR / "audio").mkdir(parents=True, exist_ok=True)
(_TEST_STORAGE_DIR / "vector_store").mkdir(parents=True, exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_STORAGE_DIR / 'notebooklm.db').as_posix()}"
os.environ["STORAGE_UPLOADS_DIR"] = str(_TEST_STORAGE_DIR / "uploads")
os.environ["STORAGE_AUDIO_DIR"] = str(_TEST_STORAGE_DIR / "audio")
os.environ["STORAGE_VECTOR_DIR"] = str(_TEST_STORAGE_DIR / "vector_store")
os.environ["DEFAULT_LLM_PROVIDER"] = "local"
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""

import api.main as api_main  # noqa: E402
import api.routers.settings as settings_router  # noqa: E402
import core.config as core_config  # noqa: E402
import core.database as core_database  # noqa: E402
from api.main import app  # noqa: E402
from core.config import settings  # noqa: E402
from core.database import Base, get_db, init_db  # noqa: E402
from core.models import Notebook  # noqa: E402
from tests.fake_provider import FakeEmbeddingProvider, FakeLLMProvider  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line("markers", "unit: fast isolated unit tests")
    config.addinivalue_line("markers", "integration: multi-component integration tests")
    config.addinivalue_line("markers", "eval: evaluation and regression tests")
    config.addinivalue_line("markers", "slow: slow-running load/stress tests")


@pytest.fixture(scope="session")
def test_temp_dir():
    yield _SESSION_TEMP_DIR
    core_database.engine.dispose()
    core_database.async_engine.sync_engine.dispose()
    shutil.rmtree(_SESSION_TEMP_DIR, ignore_errors=True)


@pytest.fixture(scope="session", autouse=True)
def isolate_test_environment(test_temp_dir: Path):
    """Ensure all filesystem, DB, vector store, and .env writes target temp_dir."""
    mp = pytest.MonkeyPatch()

    storage_dir = test_temp_dir / "storage"
    uploads_dir = storage_dir / "uploads"
    audio_dir = storage_dir / "audio"
    vector_dir = storage_dir / "vector_store"
    for d in (uploads_dir, audio_dir, vector_dir):
        d.mkdir(parents=True, exist_ok=True)

    test_db_url = f"sqlite:///{(storage_dir / 'notebooklm.db').as_posix()}"

    # Redirect BASE_DIR so settings router writes .env / .env.lock / .env.tmp into test_temp_dir
    mp.setattr(core_config, "BASE_DIR", test_temp_dir)
    mp.setattr(settings_router, "BASE_DIR", test_temp_dir)

    # Redirect settings storage paths and database URL
    mp.setattr(settings, "STORAGE_UPLOADS_DIR", uploads_dir)
    mp.setattr(settings, "STORAGE_AUDIO_DIR", audio_dir)
    mp.setattr(settings, "STORAGE_VECTOR_DIR", vector_dir)
    mp.setattr(settings, "DATABASE_URL", test_db_url)

    # Ensure core.database engines/sessionmakers point to the isolated test DB
    if str(core_database.engine.url) != test_db_url:
        isolated_engine = create_engine(
            test_db_url,
            connect_args={"check_same_thread": False},
        )
        isolated_async_engine = create_async_engine(
            settings.ASYNC_DATABASE_URL,
            connect_args={"check_same_thread": False},
        )
        isolated_session_local = sessionmaker(autocommit=False, autoflush=False, bind=isolated_engine)
        isolated_async_session_local = async_sessionmaker(
            bind=isolated_async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
        mp.setattr(core_database, "engine", isolated_engine)
        mp.setattr(core_database, "async_engine", isolated_async_engine)
        mp.setattr(core_database, "SessionLocal", isolated_session_local)
        mp.setattr(core_database, "AsyncSessionLocal", isolated_async_session_local)
        mp.setattr(api_main, "SessionLocal", isolated_session_local)

        import core.jobs.manager as jobs_manager
        import core.mcp_server as mcp_server

        mp.setattr(jobs_manager, "AsyncSessionLocal", isolated_async_session_local)
        mp.setattr(mcp_server, "SessionLocal", isolated_session_local)

    # Ensure ChromaVectorStore points to the isolated vector store directory
    import core.rag.chroma_store as chroma_module

    if Path(chroma_module.chroma_store.persist_dir).resolve() != vector_dir.resolve():
        mp.setattr(
            chroma_module,
            "chroma_store",
            chroma_module.ChromaVectorStore(persist_dir=vector_dir),
        )

    # Initialize schema on isolated test DB for tests that use SessionLocal/AsyncSessionLocal directly
    init_db()

    yield

    core_database.engine.dispose()
    core_database.async_engine.sync_engine.dispose()
    mp.undo()


@pytest.fixture(autouse=True)
def restore_settings_state(test_temp_dir: Path):
    """Snapshot and restore mutable in-memory settings and temp .env between tests."""
    snapshot = {
        "DEFAULT_LLM_PROVIDER": settings.DEFAULT_LLM_PROVIDER,
        "GEMINI_API_KEY": settings.GEMINI_API_KEY,
        "OPENAI_API_KEY": settings.OPENAI_API_KEY,
        "ANTHROPIC_API_KEY": settings.ANTHROPIC_API_KEY,
        "OLLAMA_BASE_URL": settings.OLLAMA_BASE_URL,
    }
    try:
        yield
    finally:
        for attr, value in snapshot.items():
            setattr(settings, attr, value)
        for name in (".env", ".env.tmp", ".env.lock"):
            candidate = test_temp_dir / name
            if candidate.exists():
                candidate.unlink(missing_ok=True)

@pytest.fixture(scope="session")
def test_engine():
    """Create a persistent in-memory SQLite engine with StaticPool for test session."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

@pytest.fixture
def db_session(test_engine) -> Generator[Session, None, None]:
    """Yield an isolated database session per test function."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

@pytest.fixture
def test_db_session(db_session: Session) -> Session:
    """Alias for db_session."""
    return db_session

@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient with overridden get_db dependency."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

@pytest.fixture
def test_notebook(db_session: Session) -> Notebook:
    """Fixture providing a persisted test notebook."""
    nb = Notebook(title="Pytest Test Notebook")
    db_session.add(nb)
    db_session.commit()
    db_session.refresh(nb)
    return nb

@pytest_asyncio.fixture
async def async_client(db_session: Session, monkeypatch) -> AsyncGenerator[AsyncClient, None]:
    """Async test client with dependency overrides and fake LLM/embedding providers."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    # Ensure fake LLM and embedding providers are active
    from core.rag.providers import LLMProvider
    monkeypatch.setattr(LLMProvider, "stream_response", FakeLLMProvider.stream_response)

    from core.rag import embeddings
    fake_embed = FakeEmbeddingProvider()
    monkeypatch.setattr(embeddings, "embedding_provider", fake_embed)
    from core.rag import retriever
    monkeypatch.setattr(retriever, "embedding_provider", fake_embed)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
