import io
from unittest.mock import patch


def test_upload_txt_document(client, auth_headers):
    """POST /api/v1/documents/upload should index a .txt file and return document_id."""
    content = b"The annual revenue for 2024 was $5.2 million. Expenses were $3.1 million."
    files = {"file": ("finance_report.txt", io.BytesIO(content), "text/plain")}

    response = client.post(
        "/api/v1/documents/upload",
        files=files,
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    data = response.json()
    assert "document_id" in data
    assert data["status"] == "indexed"
    assert data["num_chunks"] >= 1
    return data["document_id"]


def test_list_documents(client, auth_headers):
    """GET /api/v1/documents should return a list of documents."""
    # Upload one first
    content = b"Sample document content for listing test."
    files = {"file": ("sample.txt", io.BytesIO(content), "text/plain")}
    client.post("/api/v1/documents/upload", files=files, headers=auth_headers)

    response = client.get("/api/v1/documents", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


def test_upload_requires_auth(client):
    """Uploading without a token should return 401."""
    content = b"Some text"
    files = {"file": ("test.txt", io.BytesIO(content), "text/plain")}
    response = client.post("/api/v1/documents/upload", files=files)
    assert response.status_code == 401


def test_upload_unsupported_type(client, auth_headers):
    """Uploading an unsupported file type should return 400."""
    files = {"file": ("script.js", io.BytesIO(b"console.log('hi')"), "text/javascript")}
    response = client.post("/api/v1/documents/upload", files=files, headers=auth_headers)
    assert response.status_code == 400
