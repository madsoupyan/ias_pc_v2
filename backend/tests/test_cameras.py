def test_admin_can_create_and_list_cameras(client, auth, camera):
    assert camera["cam_id"] == "cam-01"
    assert camera["device_sn"] == "SN123456"
    assert camera["status"] == "offline"

    response = client.get("/api/v1/cameras", headers=auth)
    assert response.status_code == 200
    assert len(response.get_json()) == 1


def test_ready_stream_marks_camera_online(client, auth, camera, monkeypatch):
    from services.mediamtx_service import mediamtx_service

    monkeypatch.setattr(
        mediamtx_service, "is_path_ready", lambda cam_id: cam_id == "cam-01"
    )
    response = client.get("/api/v1/cameras", headers=auth)
    assert response.status_code == 200
    assert response.get_json()[0]["online"] is True


def test_admin_can_set_max_occupancy_capacity(client, auth):
    response = client.post(
        "/api/v1/cameras",
        headers=auth,
        json={
            "cam_id": "cam-capacity",
            "name": "Capacity Test",
            "ip": "192.168.0.107",
            "capacity": 120,
        },
    )
    assert response.status_code == 201
    assert response.get_json()["camera"]["capacity"] == 120

    response = client.put(
        "/api/v1/cameras/cam-capacity",
        headers=auth,
        json={"capacity": 80},
    )
    assert response.status_code == 200
    assert response.get_json()["camera"]["capacity"] == 80


def test_viewer_can_read_but_not_create(client, viewer_auth):
    response = client.get("/api/v1/cameras", headers=viewer_auth)
    assert response.status_code == 200

    response = client.post(
        "/api/v1/cameras",
        headers=viewer_auth,
        json={"ip": "192.168.0.10"},
    )
    assert response.status_code == 403


def test_duplicate_camera_id_is_rejected(client, auth, camera):
    response = client.post(
        "/api/v1/cameras",
        headers=auth,
        json={"cam_id": "cam-01", "name": "DUP", "ip": "192.168.0.106"},
    )
    assert response.status_code == 409


def test_invalid_camera_id_is_rejected(client, auth):
    response = client.post(
        "/api/v1/cameras",
        headers=auth,
        json={"cam_id": "../bad", "name": "BAD", "ip": "192.168.0.106"},
    )
    assert response.status_code == 400


def test_invalid_ip_is_rejected(client, auth):
    response = client.post(
        "/api/v1/cameras",
        headers=auth,
        json={"cam_id": "cam-02", "name": "BAD", "ip": "not-an-ip"},
    )
    assert response.status_code == 400


def test_update_and_delete_camera(client, auth, camera):
    response = client.put(
        "/api/v1/cameras/cam-01",
        headers=auth,
        json={"name": "LOBBY-CAM", "has_heatmap": False},
    )
    assert response.status_code == 200
    assert response.get_json()["camera"]["name"] == "LOBBY-CAM"
    assert response.get_json()["camera"]["has_heatmap"] is False

    response = client.delete("/api/v1/cameras/cam-01", headers=auth)
    assert response.status_code == 200

    response = client.get("/api/v1/cameras", headers=auth)
    assert response.get_json() == []


def test_heatmap_rejects_invalid_camera_id(client, auth):
    response = client.get("/api/v1/heatmap/bad.id/latest", headers=auth)
    assert response.status_code == 400


def test_heatmap_returns_404_without_files(client, auth, camera):
    response = client.get("/api/v1/heatmap/cam-01/latest", headers=auth)
    assert response.status_code == 404
