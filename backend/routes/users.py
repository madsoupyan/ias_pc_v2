from flask import Blueprint, jsonify, request
from sqlalchemy import or_

from extensions import db
from models import User
from utils.auth import admin_required, current_user
from utils.validation import (
    clean_string,
    parse_bool,
    validate_email,
    validate_password,
    validate_username,
)

users_bp = Blueprint("users", __name__)

VALID_ROLES = {"USER", "ADMINISTRATOR"}


def _role(value, default="USER"):
    role = str(value or default).strip().upper()
    if role == "ADMIN":
        role = "ADMINISTRATOR"
    if role not in VALID_ROLES:
        raise ValueError("Role must be USER or ADMINISTRATOR")
    return role


def _active_admin_count(exclude_id=None):
    query = User.query.filter_by(role="ADMINISTRATOR", active=True)
    if exclude_id is not None:
        query = query.filter(User.id != exclude_id)
    return query.count()


@users_bp.route("/users", methods=["GET"])
@admin_required
def get_users():
    search_query = str(request.args.get("q", "")).strip().lower()
    if search_query:
        pattern = f"%{search_query}%"
        users = (
            User.query.filter(
                or_(
                    User.username.ilike(pattern),
                    User.email.ilike(pattern),
                    User.first_name.ilike(pattern),
                    User.last_name.ilike(pattern),
                )
            )
            .order_by(User.username.asc())
            .all()
        )
    else:
        users = User.query.order_by(User.username.asc()).all()

    return jsonify([user.to_dict() for user in users]), 200


@users_bp.route("/users", methods=["POST"])
@admin_required
def add_user():
    data = request.get_json(silent=True) or {}
    try:
        username = validate_username(data.get("username"))
        password = validate_password(data.get("password"))
        email = validate_email(data.get("email", "—"))
        role = _role(data.get("role", "USER"))
        active = parse_bool(data.get("active"), True)
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "conflict", "message": "User already exists"}), 409

    new_user = User(
        username=username,
        first_name=clean_string(data.get("first_name"), 80, "—"),
        last_name=clean_string(data.get("last_name"), 80, "—"),
        email=email,
        role=role,
        auth_mode="Local account",
        active=active,
    )
    new_user.set_password(password)
    db.session.add(new_user)
    db.session.commit()

    return jsonify({"message": "User added successfully", "user": new_user.to_dict()}), 201


@users_bp.route("/users/<int:user_id>", methods=["PUT"])
@admin_required
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "not_found", "message": "User not found"}), 404

    data = request.get_json(silent=True) or {}
    actor = current_user()

    try:
        if "username" in data:
            username = validate_username(data.get("username"))
            existing = User.query.filter(User.username == username, User.id != user.id).first()
            if existing:
                return jsonify({"error": "conflict", "message": "Username already in use"}), 409
            user.username = username

        if "email" in data:
            user.email = validate_email(data.get("email"))
        if "first_name" in data:
            user.first_name = clean_string(data.get("first_name"), 80, "—")
        if "last_name" in data:
            user.last_name = clean_string(data.get("last_name"), 80, "—")
        if "role" in data:
            user.role = _role(data.get("role"))
        if "active" in data:
            user.active = parse_bool(data.get("active"), user.active)

        if data.get("password"):
            user.set_password(validate_password(data.get("password")))
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400

    # Never allow the last active administrator to be demoted or disabled.
    losing_admin = user.role != "ADMINISTRATOR" or not user.active
    if losing_admin and _active_admin_count(exclude_id=user.id) == 0:
        return (
            jsonify(
                {
                    "error": "last_admin",
                    "message": "At least one active administrator is required",
                }
            ),
            400,
        )

    if actor and actor.id == user.id and not user.active:
        return jsonify({"error": "invalid_request", "message": "You cannot disable your own account"}), 400

    db.session.commit()
    return jsonify({"message": "User updated successfully", "user": user.to_dict()}), 200


@users_bp.route("/users/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "not_found", "message": "User not found"}), 404

    actor = current_user()
    if actor and actor.id == user.id:
        return jsonify({"error": "invalid_request", "message": "You cannot delete your own account"}), 400

    if user.role == "ADMINISTRATOR" and user.active and _active_admin_count(exclude_id=user.id) == 0:
        return jsonify({"error": "last_admin", "message": "At least one active administrator is required"}), 400

    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": "User deleted successfully"}), 200
