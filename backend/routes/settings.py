from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from services.settings_service import get_all, set_many
from utils.auth import admin_required

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/settings", methods=["GET"])
@jwt_required()
def read_settings():
    return jsonify(get_all()), 200


@settings_bp.route("/settings", methods=["PUT"])
@admin_required
def update_settings():
    data = request.get_json(silent=True) or {}
    try:
        updated = set_many(data)
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400
    return jsonify({"message": "Settings saved", "settings": updated}), 200
