import logging
import threading
import time

from models import Camera
from services.mediamtx_service import mediamtx_service

logger = logging.getLogger(__name__)


def sync_camera_paths():
    """Recreate every enabled camera path in MediaMTX.

    MediaMTX stores API-created paths in memory. Re-registering after a
    MediaMTX restart keeps all cameras playable, not just the static paths in
    mediamtx.yml.
    """
    if not mediamtx_service.enabled:
        logger.info("MediaMTX API is disabled; skipping path synchronization")
        return True

    cameras = Camera.query.filter_by(enabled=True).order_by(Camera.id.asc()).all()
    if not cameras:
        return True

    all_ok = True
    for camera in cameras:
        ok, message = mediamtx_service.add_or_update_path(
            camera.cam_id, camera.ip, camera.rtsp_port or 554
        )
        if not ok:
            all_ok = False
            logger.warning("Could not synchronize MediaMTX path %s: %s", camera.cam_id, message)

    return all_ok


def start_sync_thread(app, attempts=30, delay_seconds=5):
    """Wait for MediaMTX and synchronize paths in a background thread."""
    if not app.config.get("SYNC_MEDIAMTX_ON_START", False):
        return None
    if not mediamtx_service.enabled:
        logger.info("MediaMTX API is disabled; startup path sync not started")
        return None

    def worker():
        for attempt in range(1, attempts + 1):
            with app.app_context():
                try:
                    if sync_camera_paths():
                        logger.info("MediaMTX camera paths synchronized")
                        return
                except Exception:
                    logger.exception("MediaMTX startup path synchronization failed")

            if attempt < attempts:
                time.sleep(delay_seconds)

        logger.warning("MediaMTX startup path synchronization did not complete")

    thread = threading.Thread(target=worker, name="mediamtx-sync", daemon=True)
    thread.start()
    return thread
