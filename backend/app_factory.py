import logging
import os

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from extensions import db, jwt, limiter, migrate
from models import User
from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.cameras import cameras_bp
from routes.events import events_bp
from routes.health import health_bp
from routes.ingest import ingest_bp
from routes.reports import reports_bp
from routes.settings import settings_bp
from routes.users import users_bp
from services.mediamtx_sync import start_sync_thread
from services.seed_service import seed_defaults

logger = logging.getLogger(__name__)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config["JSON_SORT_KEYS"] = False

    # nginx terminates the browser connection and forwards the client address.
    # The backend port is bound to localhost in Compose, so trusting one proxy
    # hop is safe and makes rate limiting use the real client IP.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    logging.basicConfig(
        level=logging.DEBUG if app.config.get("DEBUG") else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)

    origins = app.config.get("CORS_ORIGINS") or []
    if origins:
        CORS(
            app,
            resources={
                r"/api/*": {"origins": origins},
                r"/milesight": {"origins": origins},
                r"/health": {"origins": origins},
            },
        )

    app.register_blueprint(auth_bp, url_prefix="/api/v1")
    app.register_blueprint(cameras_bp, url_prefix="/api/v1")
    app.register_blueprint(users_bp, url_prefix="/api/v1")
    app.register_blueprint(analytics_bp, url_prefix="/api/v1")
    app.register_blueprint(events_bp, url_prefix="/api/v1")
    app.register_blueprint(settings_bp, url_prefix="/api/v1")
    app.register_blueprint(reports_bp, url_prefix="/api/v1")
    app.register_blueprint(ingest_bp)
    app.register_blueprint(health_bp)

    _register_jwt_callbacks()
    _register_error_handlers(app)

    @app.before_request
    def reject_inactive_users():
        """Reject tokens belonging to deleted or disabled accounts."""
        if not request.path.startswith("/api/v1/") or request.path == "/api/v1/login":
            return None

        try:
            verify_jwt_in_request(optional=True)
            identity = get_jwt_identity()
        except Exception:
            # Let the route's jwt_required/error handlers return the precise
            # expired/invalid-token response.
            return None

        if identity is None:
            return None

        try:
            user = db.session.get(User, int(identity))
        except (TypeError, ValueError):
            return jsonify({"error": "unauthorized", "message": "Invalid session"}), 401

        if not user:
            return jsonify({"error": "unauthorized", "message": "User no longer exists"}), 401
        if not user.active:
            return jsonify({"error": "account_disabled", "message": "Account is disabled"}), 401
        return None

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if response.content_type and response.content_type.startswith("application/json"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.cli.command("seed")
    def seed_command():
        """Create default accounts and settings."""
        seed_defaults()
        print("Default accounts and settings are ready.")

    @app.cli.command("sync-mediamtx")
    def sync_mediamtx_command():
        """Recreate all enabled camera paths in MediaMTX."""
        from services.mediamtx_sync import sync_camera_paths

        if sync_camera_paths():
            print("MediaMTX paths synchronized.")
        else:
            raise SystemExit("MediaMTX path synchronization failed.")

    if app.config.get("AUTO_CREATE_TABLES"):
        with app.app_context():
            db.create_all()
            seed_defaults()

    jwt_secret = str(app.config.get("JWT_SECRET_KEY") or "")
    secret_key = str(app.config.get("SECRET_KEY") or "")
    if len(jwt_secret) < 32 or jwt_secret in (
        "change-me-flask-secret-key",
        "generate_a_random_secure_key_here",
    ):
        logger.warning("JWT_SECRET_KEY is weak or using an insecure default value")
    if len(secret_key) < 32 or secret_key in (
        "change-me-flask-secret-key",
        "generate_a_random_secure_key_here",
    ):
        logger.warning("SECRET_KEY is weak or using an insecure default value")
    if not app.config.get("INGEST_TOKEN"):
        logger.warning("INGEST_TOKEN is empty; camera ingest will be rejected")
    admin_password = str(app.config.get("ADMIN_PASSWORD") or "")
    if admin_password and len(admin_password) < 12:
        logger.warning("ADMIN_PASSWORD is weak; change it through the Users page")

    if not os.getenv("SKIP_MEDIAMTX_SYNC"):
        start_sync_thread(app)

    return app


def _register_jwt_callbacks():
    @jwt.user_lookup_loader
    def user_lookup_callback(_jwt_header, jwt_data):
        identity = jwt_data.get("sub")
        try:
            return db.session.get(User, int(identity))
        except (TypeError, ValueError):
            return None

    @jwt.user_lookup_error_loader
    def user_lookup_error(_jwt_header, _jwt_data):
        return jsonify({"error": "unauthorized", "message": "User no longer exists"}), 401

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"error": "unauthorized", "message": reason}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"error": "unauthorized", "message": reason}), 401

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "token_expired", "message": "Session expired"}), 401

    @jwt.revoked_token_loader
    def revoked_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "unauthorized", "message": "Token revoked"}), 401

    @jwt.needs_fresh_token_loader
    def needs_fresh_token(_jwt_header, _jwt_payload):
        return jsonify({"error": "unauthorized", "message": "Fresh token required"}), 401


def _register_error_handlers(app):
    @app.errorhandler(HTTPException)
    def http_error(error):
        return (
            jsonify(
                {
                    "error": error.name.lower().replace(" ", "_"),
                    "message": error.description,
                }
            ),
            error.code,
        )

    @app.errorhandler(429)
    def rate_limited(error):
        return (
            jsonify(
                {
                    "error": "rate_limited",
                    "message": "Too many requests; please slow down",
                }
            ),
            429,
        )

    @app.errorhandler(Exception)
    def unhandled_error(error):
        logger.exception("Unhandled exception")
        return (
            jsonify(
                {
                    "error": "internal_error",
                    "message": "An unexpected server error occurred",
                }
            ),
            500,
        )
