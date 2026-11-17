import logging

from flask import current_app

from extensions import db
from models import User
from services.settings_service import ensure_defaults

logger = logging.getLogger(__name__)

HASH_PREFIXES = ("pbkdf2:", "scrypt:", "argon2:")


def _is_hash(value):
    return bool(value) and str(value).startswith(HASH_PREFIXES)


def _upsert_user(username, password, role, first_name, last_name, email):
    if not username:
        return

    user = User.query.filter_by(username=username).first()
    if user is None:
        if not password:
            logger.warning("Skipping seed for %s: no password configured", username)
            return
        user = User(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=role,
            auth_mode="Local account",
            active=True,
        )
        user.set_password(password)
        db.session.add(user)
        logger.info("Seeded %s account '%s'", role.lower(), username)
        return

    # Upgrade a legacy plaintext password in place.
    if user.password_hash and not _is_hash(user.password_hash):
        user.set_password(user.password_hash)
        logger.info("Hashed legacy password for user '%s'", username)


def migrate_plaintext_passwords():
    changed = False
    for user in User.query.all():
        if user.password_hash and not _is_hash(user.password_hash):
            user.set_password(user.password_hash)
            changed = True
            logger.info("Hashed legacy password for user '%s'", user.username)
    if changed:
        db.session.commit()


def seed_defaults():
    config = current_app.config

    admin_username = config.get("ADMIN_USERNAME", "admin")
    admin_password = config.get("ADMIN_PASSWORD") or "adminpassword"
    _upsert_user(
        admin_username,
        admin_password,
        "ADMINISTRATOR",
        "System",
        "Administrator",
        "admin@localhost",
    )

    viewer_username = config.get("VIEWER_USERNAME")
    viewer_password = config.get("VIEWER_PASSWORD")
    if viewer_username and viewer_password:
        _upsert_user(
            viewer_username,
            viewer_password,
            "USER",
            "Dashboard",
            "Viewer",
            "viewer@localhost",
        )

    ensure_defaults()
    migrate_plaintext_passwords()
    db.session.commit()

    if admin_password == "adminpassword":
        logger.warning(
            "ADMIN_PASSWORD is using the insecure fallback value. Set it in .env."
        )
