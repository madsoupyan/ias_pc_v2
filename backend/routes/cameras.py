import os

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from flask_jwt_extended import jwt_required
from sqlalchemy import or_

from extensions import db
from models import Camera
from services.mediamtx_service import mediamtx_service
from services.influx_service import influx_service  # <-- Added import
from utils.auth import admin_required
from utils.validation import (
    clean_string,
    normalize_mac,
    parse_bool,
    parse_int,
    validate_cam_id,
    validate_ip,
)

cameras_bp = Blueprint("cameras", __name__)


def _next_cam_id():
    index = Camera.query.count() + 1
    while True:
        candidate = f"cam-{index:02d}"
        if not Camera.query.filter_by(cam_id=candidate).first():
            return candidate
        index += 1


def _next_asset_no():
    return f"Asset no. {Camera.query.count() + 1:02d}"


def _serialize_camera(camera):
    data = camera.to_dict() if hasattr(camera, "to_dict") else {}
    
    region_count = getattr(camera, "region_count", 0) or 0
    regions = []
    for i in range(1, min(region_count + 1, 5)):
        name = getattr(camera, f"region_{i}_name", None) or f"Region {i}"
        people = getattr(camera, f"region_{i}_people", None)
        dwell_seconds = getattr(camera, f"region_{i}_dwell", None)
        regions.append({
            "index": i,
            "name": name,
            "people": people,
            "dwell_seconds": dwell_seconds
        })
    data["regions"] = regions
    return data


def _validate_payload(data, camera=None):
    values = {}

    if "cam_id" in data and data.get("cam_id"):
        values["cam_id"] = validate_cam_id(data.get("cam_id"))

    if "name" in data:
        values["name"] = clean_string(data.get("name"), 80)
        if not values["name"]:
            raise ValueError("Camera name is required")

    if "asset_no" in data:
        values["asset_no"] = clean_string(data.get("asset_no"), 80, "—")

    if "ip" in data or camera is None:
        values["ip"] = validate_ip(data.get("ip"))

    if "device_sn" in data:
        values["device_sn"] = clean_string(data.get("device_sn"), 120)

    if "mac_address" in data:
        values["mac_address"] = normalize_mac(data.get("mac_address"))

    if "rtsp_port" in data:
        port = parse_int(
            data.get("rtsp_port"),
            current_app.config.get("MEDIAMTX_RTSP_PORT", 554),
            1,
            65535,
        )
        if port is None:
            raise ValueError("RTSP port must be between 1 and 65535")
        values["rtsp_port"] = port

    if "capacity" in data:
        capacity = parse_int(data.get("capacity"), 0, 0, 1000000)
        if capacity is None:
            raise ValueError("Max occupancy capacity must be between 0 and 1000000")
        values["capacity"] = capacity

    if "region_count" in data:
        region_count = parse_int(data.get("region_count"), None, 0, 4)
        if region_count is None:
            raise ValueError("Region count must be between 0 and 4")
        values["region_count"] = region_count

    if "region_names" in data:
        raw_names = data.get("region_names")
        if not isinstance(raw_names, list):
            raise ValueError("Region names must be a list")
        for index, name in enumerate(raw_names[:4], 1):
            if name:
                values[f"region_{index}_name"] = clean_string(name, 80)
            else:
                values[f"region_{index}_name"] = None

    if "has_heatmap" in data:
        values["has_heatmap"] = parse_bool(data.get("has_heatmap"), True)

    if "enabled" in data:
        values["enabled"] = parse_bool(data.get("enabled"), True)

    return values


@cameras_bp.route("/cameras", methods=["GET"])
@jwt_required()
def get_cameras():
    search_query = str(request.args.get("q", "")).strip()
    query = Camera.query
    if search_query:
        pattern = f"%{search_query}%"
        query = query.filter(
            or_(
                Camera.cam_id.ilike(pattern),
                Camera.name.ilike(pattern),
                Camera.ip.ilike(pattern),
                Camera.device_sn.ilike(pattern),
                Camera.mac_address.ilike(pattern),
            )
        )
    cameras = query.order_by(Camera.name.asc()).all()
    return jsonify([_serialize_camera(camera) for camera in cameras]), 200


@cameras_bp.route("/cameras/<string:cam_id>", methods=["GET"])
@jwt_required()
def get_camera(cam_id):
    camera = Camera.query.filter_by(cam_id=cam_id).first()
    if not camera:
        return jsonify({"error": "not_found", "message": "Camera not found"}), 404
    return jsonify(_serialize_camera(camera)), 200


# --- NEW ENDPOINT FOR REGIONAL DWELL ANALYTICS ---
@cameras_bp.route("/cameras/<string:cam_id>/regions/<int:region_id>/stats", methods=["GET"])
@jwt_required()
def camera_region_stats(cam_id, region_id):
    camera = Camera.query.filter_by(cam_id=cam_id).first()
    if not camera:
        return jsonify({"error": "not_found", "message": "Camera not found"}), 404
    
    range_param = request.args.get("range", "24h")
    try:
        stats = influx_service.query_dwell_statistics(region_id=region_id, range_param=range_param)
    except Exception as exc:
        return jsonify({"error": "analytics_error", "message": str(exc)}), 500
    
    return jsonify(stats), 200


@cameras_bp.route("/cameras", methods=["POST"])
@admin_required
def add_camera():
    data = request.get_json(silent=True) or {}
    try:
        values = _validate_payload(data)
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400

    cam_id = values.get("cam_id") or _next_cam_id()
    if Camera.query.filter_by(cam_id=cam_id).first():
        return jsonify({"error": "conflict", "message": f"Camera ID '{cam_id}' already exists"}), 409

    if values.get("device_sn") and Camera.query.filter_by(device_sn=values["device_sn"]).first():
        return jsonify({"error": "conflict", "message": "Device serial number is already linked to another camera"}), 409

    if values.get("mac_address") and Camera.query.filter_by(mac_address=values["mac_address"]).first():
        return jsonify({"error": "conflict", "message": "MAC address is already linked to another camera"}), 409

    camera = Camera(
        cam_id=cam_id,
        name=values.get("name") or f"CAM-{Camera.query.count() + 1:02d}",
        asset_no=values.get("asset_no") or _next_asset_no(),
        ip=values["ip"],
        device_sn=values.get("device_sn"),
        mac_address=values.get("mac_address"),
        rtsp_port=values.get("rtsp_port", current_app.config.get("MEDIAMTX_RTSP_PORT", 554)),
        capacity=values.get("capacity", 0),
        enabled=values.get("enabled", True),
        has_heatmap=values.get("has_heatmap", True),
    )
    db.session.add(camera)
    db.session.commit()

    warning = None
    if camera.enabled:
        ok, message = mediamtx_service.add_or_update_path(
            camera.cam_id, camera.ip, camera.rtsp_port
        )
        if not ok:
            warning = message

    payload = {"message": "Camera added successfully", "camera": _serialize_camera(camera)}
    if warning:
        payload["warning"] = f"Camera saved, but MediaMTX path was not created: {warning}"
    return jsonify(payload), 201


@cameras_bp.route("/cameras/<string:cam_id>", methods=["PUT"])
@admin_required
def update_camera(cam_id):
    camera = Camera.query.filter_by(cam_id=cam_id).first()
    if not camera:
        return jsonify({"error": "not_found", "message": "Camera not found"}), 404

    data = request.get_json(silent=True) or {}
    try:
        values = _validate_payload(data, camera=camera)
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400

    if values.get("device_sn"):
        existing = Camera.query.filter(
            Camera.device_sn == values["device_sn"], Camera.id != camera.id
        ).first()
        if existing:
            return jsonify({"error": "conflict", "message": "Device serial number is already linked to another camera"}), 409

    if values.get("mac_address"):
        existing = Camera.query.filter(
            Camera.mac_address == values["mac_address"], Camera.id != camera.id
        ).first()
        if existing:
            return jsonify({"error": "conflict", "message": "MAC address is already linked to another camera"}), 409

    for key, value in values.items():
        if key == "cam_id" and value != camera.cam_id:
            continue
        setattr(camera, key, value)

    db.session.commit()

    warning = None
    if camera.enabled:
        ok, message = mediamtx_service.add_or_update_path(
            camera.cam_id, camera.ip, camera.rtsp_port
        )
        if not ok:
            warning = message
    else:
        mediamtx_service.remove_path(camera.cam_id)

    payload = {"message": "Camera updated successfully", "camera": _serialize_camera(camera)}
    if warning:
        payload["warning"] = f"Camera saved, but MediaMTX path was not updated: {warning}"
    return jsonify(payload), 200


@cameras_bp.route("/cameras/<string:cam_id>", methods=["DELETE"])
@admin_required
def delete_camera(cam_id):
    camera = Camera.query.filter_by(cam_id=cam_id).first()
    if not camera:
        return jsonify({"error": "not_found", "message": "Camera not found"}), 404

    mediamtx_service.remove_path(camera.cam_id)
    db.session.delete(camera)
    db.session.commit()
    return jsonify({"message": f"Camera '{cam_id}' deleted successfully"}), 200


@cameras_bp.route("/heatmap/<string:cam_id>/latest", methods=["GET"])
@jwt_required()
def latest_heatmap(cam_id):
    try:
        validate_cam_id(cam_id)
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400

    root = os.path.realpath(current_app.config.get("FTP_SHARED_PATH", "/app/ftp_data"))
    camera = Camera.query.filter_by(cam_id=cam_id).first()

    folders = [cam_id]
    if camera:
        for value in (camera.device_sn, camera.mac_address):
            if value and value not in folders:
                folders.append(value)

    image_files = []
    allowed_extensions = (".jpg", ".jpeg", ".png")
    for folder_name in folders:
        folder = os.path.realpath(os.path.join(root, folder_name))
        if folder != root and not folder.startswith(root + os.sep):
            continue
        if not os.path.isdir(folder):
            continue
        for current_root, _, files in os.walk(folder):
            for filename in files:
                if not filename.lower().endswith(allowed_extensions):
                    continue
                candidate = os.path.join(current_root, filename)
                if os.path.islink(candidate):
                    continue
                real_file = os.path.realpath(candidate)
                if not real_file.startswith(root + os.sep):
                    continue
                if os.path.isfile(real_file):
                    image_files.append(real_file)

    if not image_files:
        return jsonify({"error": "not_found", "message": "No heatmap available for this camera"}), 404

    latest_file = max(image_files, key=os.path.getmtime)
    return send_from_directory(
        os.path.dirname(latest_file),
        os.path.basename(latest_file),
        max_age=0,
    )


@cameras_bp.route("/cameras/<string:cam_id>/refresh", methods=["POST"])
@admin_required
def refresh_camera_path(cam_id):
    camera = Camera.query.filter_by(cam_id=cam_id).first()
    if not camera:
        return jsonify({"error": "not_found", "message": "Camera not found"}), 404

    ok, message = mediamtx_service.add_or_update_path(
        camera.cam_id, camera.ip, camera.rtsp_port
    )
    status = 200 if ok else 502
    return jsonify({"success": ok, "message": message}), status
