from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from models import Camera
from services.influx_service import RANGE_DURATIONS, InfluxServiceError, influx_service
from services.settings_service import get_int
from utils.validation import parse_iso_datetime

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/analytics", methods=["GET"])
@jwt_required()
def analytics():
    time_range = str(request.args.get("range", "1h")).strip() or "1h"
    start_custom = None
    end_custom = None

    if time_range == "custom":
        try:
            start_custom = parse_iso_datetime(request.args.get("start"))
            end_custom = parse_iso_datetime(request.args.get("end"))
        except ValueError as exc:
            return jsonify({"error": "invalid_request", "message": str(exc)}), 400
        if not start_custom or not end_custom:
            return (
                jsonify(
                    {
                        "error": "invalid_request",
                        "message": "Custom range requires start and end timestamps",
                    }
                ),
                400,
            )
    elif time_range not in RANGE_DURATIONS:
        return jsonify({"error": "invalid_request", "message": "Invalid time range"}), 400

    try:
        data = influx_service.query_analytics(
            range_param=time_range,
            start_custom=start_custom,
            end_custom=end_custom,
        )
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400
    except InfluxServiceError:
        return (
            jsonify(
                {
                    "error": "influx_unavailable",
                    "message": "Analytics storage is temporarily unavailable",
                }
            ),
            503,
        )

    cameras = Camera.query.all()
    data["cameras_online"] = sum(1 for camera in cameras if camera.is_online())
    data["cameras_total"] = len(cameras)
    data["occupancy_threshold"] = get_int("occupancy_threshold", 80)
    # The camera's human_capacity field is current occupancy, not the store's
    # maximum. Use the administrator-configured camera capacity for the
    # occupancy percentage alert.
    data.setdefault("totals", {})["capacity"] = Camera.configured_capacity_total()
    return jsonify(data), 200
