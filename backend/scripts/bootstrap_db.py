"""Bring the database schema up to date.

Fresh databases are created with Alembic. Databases created by the old
``db.create_all()`` version are renamed to legacy tables, migrated to the new
schema, and copied over without losing users or cameras.
"""

import logging
import os

from flask_migrate import upgrade
from sqlalchemy import inspect, text

# Importing the app factory may start background work. Migrations must finish
# before anything touches the camera tables.
os.environ.setdefault("SKIP_MEDIAMTX_SYNC", "1")

from app import app
from extensions import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("bootstrap_db")


def _table_names():
    return set(inspect(db.engine).get_table_names())


def _rename_legacy_tables():
    with db.engine.begin() as connection:
        connection.execute(text("ALTER TABLE users RENAME TO legacy_users"))
        connection.execute(text("ALTER TABLE cameras RENAME TO legacy_cameras"))


def _copy_legacy_data():
    with db.engine.begin() as connection:
        connection.execute(
            text(
                """
                INSERT INTO users
                    (id, username, password, first_name, last_name, email,
                     role, auth_mode, active, created_at, last_login)
                SELECT
                    id, username, password, first_name, last_name, email,
                    COALESCE(role, 'USER'),
                    COALESCE(auth_mode, 'Local account'),
                    COALESCE(active, TRUE),
                    created_at, NULL
                FROM legacy_users
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO cameras
                    (id, cam_id, name, asset_no, ip, device_sn, mac_address,
                     rtsp_port, enabled, has_heatmap, entry, exit, occupancy,
                     capacity, last_seen, created_at, updated_at)
                SELECT
                    id, cam_id, name, asset_no, ip, NULL, NULL,
                    554,
                    CASE WHEN COALESCE(status, 'active') = 'active'
                         THEN TRUE ELSE FALSE END,
                    COALESCE(has_heatmap, TRUE),
                    COALESCE(entry, 0), COALESCE(exit, 0), 0, 0,
                    last_updated,
                    COALESCE(last_updated, CURRENT_TIMESTAMP),
                    COALESCE(last_updated, CURRENT_TIMESTAMP)
                FROM legacy_cameras
                """
            )
        )

        # Explicit IDs do not advance PostgreSQL sequences automatically.
        if db.engine.dialect.name == "postgresql":
            for table in ("users", "cameras"):
                connection.execute(
                    text(
                        f"""
                        SELECT setval(
                            pg_get_serial_sequence('{table}', 'id'),
                            COALESCE((SELECT MAX(id) FROM {table}), 1),
                            (SELECT COUNT(*) > 0 FROM {table})
                        )
                        """
                    )
                )

        connection.execute(text("DROP TABLE legacy_users"))
        connection.execute(text("DROP TABLE legacy_cameras"))


def main():
    with app.app_context():
        tables = _table_names()
        legacy = "users" in tables and "alembic_version" not in tables

        if legacy:
            logger.info("Legacy database detected; preserving users and cameras")
            _rename_legacy_tables()

        upgrade()

        tables = _table_names()
        if "legacy_users" in tables and "legacy_cameras" in tables:
            with db.engine.connect() as connection:
                user_count = connection.execute(text("SELECT COUNT(*) FROM users")).scalar() or 0
                camera_count = connection.execute(text("SELECT COUNT(*) FROM cameras")).scalar() or 0
            if user_count == 0 and camera_count == 0:
                _copy_legacy_data()
                logger.info("Legacy data copied into the new schema")
            else:
                logger.warning(
                    "Legacy tables are present but the new tables already contain data; "
                    "leaving legacy tables untouched"
                )

        logger.info("Database schema is up to date")


if __name__ == "__main__":
    main()
