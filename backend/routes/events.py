from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func

from extensions import db
from models import Event
from utils.auth import admin_required
from utils.validation import parse_int

events_bp = Blueprint("events", __name__)


@events_bp.route("/events", methods=["GET"])
@jwt_required()
def get_events():
    limit = parse_int(request.args.get("limit"), 20, 1, 100)
    offset = parse_int(request.args.get("offset"), 0, 0, 100000)
    cam_id = str(request.args.get("cam_id", "")).strip()
    event_type = str(request.args.get("type", "")).strip().lower()

    query = Event.query
    if cam_id:
        query = query.filter(func.lower(Event.cam_id) == cam_id.lower())
    if event_type in ("entry", "exit"):
        query = query.filter(Event.event_type == event_type)

    total = query.count()
    events = (
        query.order_by(Event.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return (
        jsonify({"events": [event.to_dict() for event in events], "total": total}),
        200,
    )


@events_bp.route("/events", methods=["DELETE"])
@admin_required
def clear_events():
    deleted = Event.query.delete(synchronize_session=False)
    db.session.commit()
    return jsonify({"message": "Events cleared", "deleted": deleted}), 200
