import hmac
from functools import wraps

from flask import current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from extensions import db
from models import User


def current_user():
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        return db.session.get(User, int(identity))
    except (TypeError, ValueError):
        return None


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = current_user()
        if not user:
            return jsonify({"error": "unauthorized", "message": "User no longer exists"}), 401
        if not user.active:
            return jsonify({"error": "account_disabled", "message": "Account is disabled"}), 401
        # Check the current database role, not the role embedded in the token,
        # so demoting an administrator takes effect immediately.
        if not user.is_admin:
            return jsonify({"error": "forbidden", "message": "Administrator access required"}), 403
        return fn(*args, **kwargs)

    return wrapper


def require_ingest_token(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        expected = current_app.config.get("INGEST_TOKEN") or ""
        required = current_app.config.get("REQUIRE_INGEST_TOKEN", True)

        if not required:
            return fn(*args, **kwargs)

        provided = request.headers.get("X-Ingest-Token") or request.args.get("token") or ""
        allowed_ips = {
            str(ip).strip()
            for ip in current_app.config.get("INGEST_ALLOWED_IPS", [])
            if str(ip).strip()
        }
        client_ip = request.remote_addr or ""

        # A camera that cannot send custom headers/tokens can be explicitly
        # allowlisted by source IP. Invalid tokens are still rejected.
        if not provided and client_ip in allowed_ips:
            return fn(*args, **kwargs)

        if not expected:
            return (
                jsonify(
                    {
                        "error": "ingest_not_configured",
                        "message": "Camera ingest token is not configured on the server",
                    }
                ),
                503,
            )

        if not provided or not hmac.compare_digest(str(provided), str(expected)):
            return jsonify({"error": "unauthorized", "message": "Invalid ingest token"}), 401

        return fn(*args, **kwargs)

    return wrapper
