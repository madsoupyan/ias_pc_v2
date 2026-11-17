def test_settings_are_readable_by_any_authenticated_user(client, viewer_auth):
    response = client.get("/api/v1/settings", headers=viewer_auth)
    assert response.status_code == 200
    data = response.get_json()
    assert data["site_name"] == "Integrated Automation System"
    assert data["occupancy_threshold"] == 80


def test_viewer_cannot_update_settings(client, viewer_auth):
    response = client.put(
        "/api/v1/settings",
        headers=viewer_auth,
        json={"occupancy_threshold": 90},
    )
    assert response.status_code == 403


def test_admin_can_update_settings(client, auth):
    response = client.put(
        "/api/v1/settings",
        headers=auth,
        json={
            "site_name": "Retail HQ",
            "occupancy_threshold": 75,
            "refresh_interval_seconds": 20,
        },
    )
    assert response.status_code == 200
    assert response.get_json()["settings"]["site_name"] == "Retail HQ"

    response = client.get("/api/v1/settings", headers=auth)
    assert response.get_json()["occupancy_threshold"] == 75


def test_invalid_settings_are_rejected(client, auth):
    response = client.put(
        "/api/v1/settings",
        headers=auth,
        json={"occupancy_threshold": 500},
    )
    assert response.status_code == 400
