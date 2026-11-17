from services.influx_service import RANGE_DURATIONS, InfluxServiceError, influx_service


def _analytics_payload():
    return {
        "range": "1h",
        "start": "2026-01-01T00:00:00+00:00",
        "stop": "2026-01-01T01:00:00+00:00",
        "window": "1m",
        "totals": {"in": 12, "out": 7, "sum": 5, "capacity": 50, "traffic": 19},
        "increase_rate": 20.0,
        "records": [],
        "device_totals": [{"device": "SN123456", "in": 12, "out": 7}],
        "time_series": [],
    }


def test_analytics_returns_totals_and_camera_counts(client, auth, camera, monkeypatch):
    monkeypatch.setattr(
        influx_service, "query_analytics", lambda **kwargs: _analytics_payload()
    )
    response = client.get("/api/v1/analytics?range=1h", headers=auth)
    assert response.status_code == 200
    data = response.get_json()
    assert data["totals"]["in"] == 12
    assert data["cameras_total"] == 1
    assert data["cameras_online"] == 0
    assert data["occupancy_threshold"] == 80


def test_common_range_aliases_are_supported():
    for value in ("1d", "7d", "30d", "90d", "365d"):
        assert value in RANGE_DURATIONS


def test_analytics_uses_configured_camera_capacity(client, auth, camera, monkeypatch):
    monkeypatch.setattr(
        influx_service, "query_analytics", lambda **kwargs: _analytics_payload()
    )
    response = client.put(
        f"/api/v1/cameras/{camera['cam_id']}",
        headers=auth,
        json={"capacity": 120},
    )
    assert response.status_code == 200

    response = client.get("/api/v1/analytics?range=1h", headers=auth)
    assert response.status_code == 200
    assert response.get_json()["totals"]["capacity"] == 120


def test_analytics_rejects_invalid_range(client, auth):
    response = client.get("/api/v1/analytics?range=99h", headers=auth)
    assert response.status_code == 400


def test_analytics_requires_custom_dates(client, auth):
    response = client.get("/api/v1/analytics?range=custom", headers=auth)
    assert response.status_code == 400


def test_analytics_returns_503_when_influx_fails(client, auth, monkeypatch):
    def fail(**kwargs):
        raise InfluxServiceError("down")

    monkeypatch.setattr(influx_service, "query_analytics", fail)
    response = client.get("/api/v1/analytics?range=1h", headers=auth)
    assert response.status_code == 503
