import time

from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import text

from extensions import db
from models import Camera
from services.influx_service import influx_service
from services.mediamtx_service import mediamtx_service

health_bp = Blueprint("health", __name__)


def _database_check():
    started = time.perf_counter()
    try:
        db.session.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }
    except Exception as exc:
        return {"status": "error", "message": str(exc)}


@health_bp.route("/health", methods=["GET"])
def health():
    database = _database_check()
    healthy = database["status"] == "ok"
    return (
        jsonify(
            {
                "status": "healthy" if healthy else "unhealthy",
                "service": "ias-backend",
                "version": current_app.config.get("APP_VERSION"),
                "database": database["status"],
            }
        ),
        200 if healthy else 503,
    )


@health_bp.route("/api/v1/health", methods=["GET"])
@jwt_required()
def detailed_health():
    database = _database_check()
    influx = influx_service.health()
    mediamtx = mediamtx_service.health()

    cameras = Camera.query.all()
    online = sum(1 for camera in cameras if camera.is_online())

    statuses = [database.get("status"), influx.get("status"), mediamtx.get("status")]
    if database.get("status") != "ok":
        overall = "error"
    elif any(status in ("error", "disabled") for status in statuses):
        overall = "degraded"
    else:
        overall = "ok"

    return (
        jsonify(
            {
                "status": overall,
                "version": current_app.config.get("APP_VERSION"),
                "checks": {
                    "database": database,
                    "influxdb": influx,
                    "mediamtx": mediamtx,
                },
                "cameras": {
                    "online": online,
                    "total": len(cameras),
                },
            }
        ),
        503 if overall == "error" else 200,
    )
