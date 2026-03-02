import io
from unittest.mock import patch, MagicMock


def _upload_document(client, auth_headers, content=b"Revenue was $5M in 2024."):
    """Helper: upload a doc and return its document_id."""
    files = {"file": ("report.txt", io.BytesIO(content), "text/plain")}
    resp = client.post("/api/v1/documents/upload", files=files, headers=auth_headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["document_id"]


def test_ask_returns_answer(client, auth_headers, mock_qdrant):
    """POST /api/v1/ask should return answer and sources."""
    # Mock Qdrant to return a relevant hit
    mock_hit = MagicMock()
    mock_hit.score = 0.95
    mock_hit.payload = {
        "document_id": "1",
        "chunk_index": 0,
        "source": "report.txt",
        "text_excerpt": "Revenue was $5M in 2024.",
    }
    mock_qdrant.query_points.return_value = MagicMock(points=[mock_hit])

    doc_id = _upload_document(client, auth_headers)

    response = client.post(
        "/api/v1/ask",
        json={"question": "What was the revenue?", "document_id": doc_id},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert "answer" in data
    assert len(data["answer"]) > 0
    assert isinstance(data["sources"], list)


def test_ask_unknown_document(client, auth_headers):
    """POST /api/v1/ask with non-existent document_id should return 404."""
    response = client.post(
        "/api/v1/ask",
        json={"question": "What happened?", "document_id": 99999},
        headers=auth_headers,
    )
    assert response.status_code == 404


def test_chat_history_empty_initially(client, auth_headers):
    """GET /api/v1/chat/{id}/history on a new doc should return empty list."""
    doc_id = _upload_document(client, auth_headers, content=b"Test history document.")
    response = client.get(f"/api/v1/chat/{doc_id}/history", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []


def test_auth_register_and_login():
    """Auth flow: register creates user, login returns valid token."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import get_db
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base
    from app.models import user, document, chat  # noqa

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        reg = c.post("/api/v1/auth/register", json={
            "email": "newuser@example.com",
            "password": "secure123",
            "name": "New User",
        })
        assert reg.status_code == 201
        assert "access_token" in reg.json()

        login = c.post("/api/v1/auth/login", json={
            "email": "newuser@example.com",
            "password": "secure123",
        })
        assert login.status_code == 200
        assert "access_token" in login.json()
    app.dependency_overrides.clear()
