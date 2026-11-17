import os
from datetime import timedelta


def env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def env_int(name, default):
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def env_list(name, default=None):
    value = os.getenv(name, "")
    if not value:
        return list(default or [])
    return [item.strip() for item in value.split(",") if item.strip()]


class Config:
    APP_NAME = "Integrated Automation System"
    APP_VERSION = "1.1.0"
    ENVIRONMENT = os.getenv("ENVIRONMENT", "production")
    DEBUG = env_bool("FLASK_DEBUG", False)

    # Flask / JWT
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-flask-secret-key")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=env_int("JWT_EXPIRES_HOURS", 12))
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"
    FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
    FLASK_PORT = env_int("FLASK_PORT", 5000)
    MAX_CONTENT_LENGTH = env_int("MAX_CONTENT_LENGTH", 1024 * 1024)

    # Database
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:////app/data/ias.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    AUTO_CREATE_TABLES = env_bool("AUTO_CREATE_TABLES", False)

    # InfluxDB. Keep both legacy and current variable names working.
    INFLUX_URL = (
        os.getenv("INFLUX_URL")
        or os.getenv("INFLUXDB_URL")
        or "http://influxdb:8086"
    )
    INFLUX_TOKEN = (
        os.getenv("INFLUX_TOKEN")
        or os.getenv("INFLUXDB_TOKEN")
        or os.getenv("INFLUXDB_INIT_ADMIN_TOKEN")
        or ""
    )
    INFLUX_ORG = os.getenv("INFLUX_ORG") or os.getenv("INFLUXDB_ORG") or "camart"
    INFLUX_BUCKET = (
        os.getenv("INFLUX_BUCKET")
        or os.getenv("INFLUXDB_BUCKET")
        or "people_count"
    )
    INFLUX_TIMEOUT_MS = env_int("INFLUX_TIMEOUT_MS", 10000)

    # Camera ingest security. Cameras send this in X-Ingest-Token or ?token=.
    # INGEST_ALLOWED_IPS is a fallback for cameras that cannot send a token.
    INGEST_TOKEN = os.getenv("INGEST_TOKEN", "")
    REQUIRE_INGEST_TOKEN = env_bool("REQUIRE_INGEST_TOKEN", True)
    INGEST_ALLOWED_IPS = env_list("INGEST_ALLOWED_IPS", [])
    # Cameras often send local wall-clock timestamps without an offset.
    INGEST_TIMEZONE = os.getenv("INGEST_TIMEZONE", "UTC")

    # CORS. Empty means same-origin only (nginx/Vite proxy).
    CORS_ORIGINS = env_list("CORS_ORIGINS", [])

    # Rate limiting
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "300 per minute")
    RATELIMIT_HEADERS_ENABLED = True
    LOGIN_RATE_LIMIT = os.getenv("LOGIN_RATE_LIMIT", "10 per minute")
    INGEST_RATE_LIMIT = os.getenv("INGEST_RATE_LIMIT", "240 per minute")

    # MediaMTX control API and RTSP source defaults
    MEDIAMTX_API_URL = os.getenv("MEDIAMTX_API_URL", "http://mediamtx:9997")
    MEDIAMTX_API_USERNAME = os.getenv("MEDIAMTX_API_USERNAME", "")
    MEDIAMTX_API_PASSWORD = os.getenv("MEDIAMTX_API_PASSWORD", "")
    MEDIAMTX_RTSP_USERNAME = os.getenv("MEDIAMTX_RTSP_USERNAME", "admin")
    MEDIAMTX_RTSP_PASSWORD = os.getenv("MEDIAMTX_RTSP_PASSWORD", "")
    MEDIAMTX_RTSP_PATH = os.getenv("MEDIAMTX_RTSP_PATH", "main")
    MEDIAMTX_RTSP_PORT = env_int("MEDIAMTX_RTSP_PORT", 554)
    MEDIAMTX_WEBRTC_PORT = env_int("MEDIAMTX_WEBRTC_PORT", 8889)
    SYNC_MEDIAMTX_ON_START = env_bool("SYNC_MEDIAMTX_ON_START", False)

    # Storage
    FTP_SHARED_PATH = os.getenv("FTP_SHARED_PATH", "/app/ftp_data")
    HEATMAP_DIR = os.getenv("HEATMAP_DIR", "/app/heatmaps")
    OFFLINE_TIMEOUT_SECONDS = env_int("OFFLINE_TIMEOUT_SECONDS", 300)

    # Default accounts
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
    VIEWER_USERNAME = os.getenv("VIEWER_USERNAME", "viewer")
    VIEWER_PASSWORD = os.getenv("VIEWER_PASSWORD", "")
