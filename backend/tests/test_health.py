def test_health_returns_ok(client):
    """GET /api/v1/health should return 200 with status=ok."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert isinstance(data["qdrant"], bool)
