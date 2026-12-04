def test_health_and_readiness(client):
    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    ready = client.get("/readyz")
    assert ready.status_code == 200
    body = ready.get_json()
    assert body["database"] == "up"
    assert body["ai"]["enabled"] is True


def test_openapi_documents_all_modules(client):
    response = client.get("/api/openapi.json")
    assert response.status_code == 200
    spec = response.get_json()
    paths = set(spec["paths"])
    assert "/auth/register" in paths
    assert "/chat/sessions/{session_id}/messages" in paths
    assert "/materi/chapters" in paths
    assert "/feedback" in paths
    assert "jwt" in spec["components"]["securitySchemes"]
