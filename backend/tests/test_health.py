from services.influx_service import influx_service


def test_public_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "healthy"


def test_detailed_health_requires_auth(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 401


def test_detailed_health_reports_services(client, auth, camera, monkeypatch):
    monkeypatch.setattr(
        influx_service, "health", lambda: {"status": "ok", "latency_ms": 1.0}
    )
    response = client.get("/api/v1/health", headers=auth)
    assert response.status_code == 200
    data = response.get_json()
    assert data["checks"]["database"]["status"] == "ok"
    assert data["cameras"]["total"] == 1
