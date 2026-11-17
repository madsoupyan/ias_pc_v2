def test_admin_can_create_user(client, auth):
    response = client.post(
        "/api/v1/users",
        headers=auth,
        json={
            "username": "operator",
            "password": "operator-pass",
            "first_name": "Ops",
            "last_name": "User",
            "email": "ops@example.com",
            "role": "USER",
        },
    )
    assert response.status_code == 201
    assert response.get_json()["user"]["username"] == "operator"

    response = client.get("/api/v1/users?q=operator", headers=auth)
    assert response.status_code == 200
    assert len(response.get_json()) == 1


def test_viewer_cannot_list_users(client, viewer_auth):
    response = client.get("/api/v1/users", headers=viewer_auth)
    assert response.status_code == 403


def test_short_password_is_rejected(client, auth):
    response = client.post(
        "/api/v1/users",
        headers=auth,
        json={"username": "shortpass", "password": "short"},
    )
    assert response.status_code == 400


def test_new_user_can_be_created_disabled(client, auth):
    response = client.post(
        "/api/v1/users",
        headers=auth,
        json={
            "username": "disableduser",
            "password": "disabled-password",
            "role": "USER",
            "active": False,
        },
    )
    assert response.status_code == 201
    assert response.get_json()["user"]["active"] is False

    login = client.post(
        "/api/v1/login",
        json={"username": "disableduser", "password": "disabled-password"},
    )
    assert login.status_code == 403


def test_disabled_user_token_is_rejected_immediately(client, auth):
    created = client.post(
        "/api/v1/users",
        headers=auth,
        json={"username": "tokenuser", "password": "token-password"},
    ).get_json()["user"]

    login = client.post(
        "/api/v1/login",
        json={"username": "tokenuser", "password": "token-password"},
    )
    token = login.get_json()["access_token"]

    response = client.put(
        f"/api/v1/users/{created['id']}",
        headers=auth,
        json={"active": False},
    )
    assert response.status_code == 200

    response = client.get(
        "/api/v1/cameras",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


def test_demoted_admin_token_loses_admin_access(client, auth):
    created = client.post(
        "/api/v1/users",
        headers=auth,
        json={
            "username": "tempadmin",
            "password": "temp-admin-password",
            "role": "ADMINISTRATOR",
        },
    ).get_json()["user"]

    login = client.post(
        "/api/v1/login",
        json={"username": "tempadmin", "password": "temp-admin-password"},
    )
    token = login.get_json()["access_token"]

    response = client.put(
        f"/api/v1/users/{created['id']}",
        headers=auth,
        json={"role": "USER"},
    )
    assert response.status_code == 200

    response = client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_user_can_be_updated_and_deleted(client, auth):
    created = client.post(
        "/api/v1/users",
        headers=auth,
        json={"username": "tempuser", "password": "temp-password"},
    ).get_json()["user"]

    response = client.put(
        f"/api/v1/users/{created['id']}",
        headers=auth,
        json={"active": False, "first_name": "Disabled"},
    )
    assert response.status_code == 200
    assert response.get_json()["user"]["active"] is False

    response = client.delete(f"/api/v1/users/{created['id']}", headers=auth)
    assert response.status_code == 200
