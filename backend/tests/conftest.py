import pytest
from sqlalchemy.pool import StaticPool

from app_factory import create_app
from config import Config
from extensions import db
from services.mediamtx_service import mediamtx_service


class TestConfig(Config):
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret"
    JWT_SECRET_KEY = "test-jwt-secret-0123456789abcdef"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }
    AUTO_CREATE_TABLES = True
    RATELIMIT_ENABLED = False
    RATELIMIT_STORAGE_URI = "memory://"
    INGEST_TOKEN = "test-ingest-token"
    REQUIRE_INGEST_TOKEN = True
    INGEST_TIMEZONE = "Asia/Shanghai"
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin-test-password"
    VIEWER_USERNAME = "viewer"
    VIEWER_PASSWORD = "viewer-test-password"
    MEDIAMTX_API_URL = ""
    OFFLINE_TIMEOUT_SECONDS = 300
    INFLUX_URL = "http://influx-test:8086"
    INFLUX_TOKEN = "test-token"


@pytest.fixture()
def app(monkeypatch):
    monkeypatch.setattr(mediamtx_service, "base_url", "")
    application = create_app(TestConfig)
    with application.app_context():
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_token(client):
    response = client.post(
        "/api/v1/login",
        json={"username": "admin", "password": "admin-test-password"},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]


@pytest.fixture()
def viewer_token(client):
    response = client.post(
        "/api/v1/login",
        json={"username": "viewer", "password": "viewer-test-password"},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]


@pytest.fixture()
def auth(admin_token):
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture()
def viewer_auth(viewer_token):
    return {"Authorization": f"Bearer {viewer_token}"}


@pytest.fixture()
def camera(client, auth):
    response = client.post(
        "/api/v1/cameras",
        headers=auth,
        json={
            "cam_id": "cam-01",
            "name": "FRONT-CAM",
            "ip": "192.168.0.105",
            "device_sn": "SN123456",
            "has_heatmap": True,
        },
    )
    assert response.status_code == 201
    return response.get_json()["camera"]
