def test_login_success(client):
    response = client.post(
        "/api/v1/login",
        json={"username": "admin", "password": "admin-test-password"},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["access_token"]
    assert data["user"]["role"] == "ADMINISTRATOR"
    assert "password" not in data["user"]


def test_login_rejects_wrong_password(client):
    response = client.post(
        "/api/v1/login",
        json={"username": "admin", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_protected_route_requires_token(client):
    response = client.get("/api/v1/cameras")
    assert response.status_code == 401


def test_me_returns_current_user(client, auth):
    response = client.get("/api/v1/me", headers=auth)
    assert response.status_code == 200
    assert response.get_json()["username"] == "admin"


def test_change_password(client, auth):
    response = client.post(
        "/api/v1/change-password",
        headers=auth,
        json={
            "current_password": "admin-test-password",
            "new_password": "new-admin-password",
        },
    )
    assert response.status_code == 200

    login = client.post(
        "/api/v1/login",
        json={"username": "admin", "password": "new-admin-password"},
    )
    assert login.status_code == 200
