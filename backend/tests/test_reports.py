from services.influx_service import influx_service


def _report_payload():
    return {
        "totals": {"in": 12, "out": 7, "sum": 5, "capacity": 50, "traffic": 19},
        "increase_rate": 20.0,
        "device_totals": [{"device": "SN123456", "in": 12, "out": 7}],
    }


def test_report_maps_devices_to_cameras(client, auth, camera, monkeypatch):
    monkeypatch.setattr(
        influx_service, "query_analytics", lambda **kwargs: _report_payload()
    )
    response = client.get("/api/v1/reports?type=monthly", headers=auth)
    assert response.status_code == 200
    data = response.get_json()
    assert data["totals"]["in"] == 12
    assert data["cameras"][0]["cam_id"] == "cam-01"
    assert data["cameras"][0]["entry"] == 12


def test_report_csv_export(client, auth, camera, monkeypatch):
    monkeypatch.setattr(
        influx_service, "query_analytics", lambda **kwargs: _report_payload()
    )
    response = client.get("/api/v1/reports?type=monthly&format=csv", headers=auth)
    assert response.status_code == 200
    assert response.content_type.startswith("text/csv")
    assert b"FRONT-CAM" in response.data


def test_report_csv_neutralizes_formula_cells(client, auth, camera, monkeypatch):
    monkeypatch.setattr(
        influx_service, "query_analytics", lambda **kwargs: _report_payload()
    )
    client.put(
        "/api/v1/cameras/cam-01",
        headers=auth,
        json={"name": "=SUM(A1)"},
    )

    response = client.get("/api/v1/reports?type=monthly&format=csv", headers=auth)
    assert response.status_code == 200
    assert b"'=SUM(A1)" in response.data


def test_invalid_report_type_is_rejected(client, auth):
    response = client.get("/api/v1/reports?type=hourly", headers=auth)
    assert response.status_code == 400
