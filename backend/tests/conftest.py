"""
Pytest configuration and shared fixtures.

Run tests with:
    cd backend && python -m pytest tests/ -v

Tests use an in-memory SQLite DB and mocked Qdrant/Gemini clients,
so no external services or API keys are needed.
"""
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.config import get_settings


# ── In-memory SQLite for testing ─────────────────────────────

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(bind=test_engine, autocommit=False, autoflush=False)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Create tables once for the test session."""
    from app.models import user, document, chat  # noqa: F401
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db():
    """Per-test DB session."""
    db = TestingSessionLocal()
    yield db
    db.close()


# ── Mock external services ────────────────────────────────────

@pytest.fixture(autouse=True)
def mock_qdrant(monkeypatch):
    """Mock Qdrant client so tests don't need a running Qdrant instance."""
    mock_client = MagicMock()
    mock_client.get_collections.return_value = MagicMock(collections=[])
    mock_client.query_points.return_value = MagicMock(points=[])
    mock_client.upsert.return_value = None
    mock_client.create_collection.return_value = None
    mock_client.delete.return_value = None

    with patch("app.services.vector_db._client", mock_client):
        with patch("app.services.vector_db.get_qdrant_client", return_value=mock_client):
            yield mock_client


@pytest.fixture(autouse=True)
def mock_gemini(monkeypatch):
    """Mock Google Gemini client so tests don't need an API key."""
    fake_embedding = [0.1] * 768

    mock_embed_response = MagicMock()
    mock_embed_response.embeddings = [MagicMock(values=fake_embedding)]

    mock_generate_response = MagicMock()
    mock_generate_response.text = "This is a test answer from the mocked LLM."

    mock_client = MagicMock()
    mock_client.models.embed_content.return_value = mock_embed_response
    mock_client.models.generate_content.return_value = mock_generate_response

    with patch("app.services.embeddings._client", mock_client):
        with patch("app.services.embeddings._get_client", return_value=mock_client):
            with patch("app.services.rag._genai_client", mock_client):
                with patch("app.services.rag._get_genai_client", return_value=mock_client):
                    yield mock_client


# ── FastAPI test client ───────────────────────────────────────

@pytest.fixture
def client():
    """FastAPI TestClient with overridden DB."""
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(client):
    """Register + login a test user and return Authorization headers."""
    client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "testpassword",
        "name": "Test User",
    })
    resp = client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "testpassword",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
