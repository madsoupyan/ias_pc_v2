import logging
import time
from urllib.parse import quote

import requests

from config import Config

logger = logging.getLogger(__name__)


class MediaMTXService:
    def __init__(self):
        self.base_url = (Config.MEDIAMTX_API_URL or "").rstrip("/")
        self.username = Config.MEDIAMTX_API_USERNAME
        self.password = Config.MEDIAMTX_API_PASSWORD
        self.rtsp_username = Config.MEDIAMTX_RTSP_USERNAME
        self.rtsp_password = Config.MEDIAMTX_RTSP_PASSWORD
        self.rtsp_path = Config.MEDIAMTX_RTSP_PATH
        self._path_ready_cache = {}

    @property
    def enabled(self):
        return bool(self.base_url)

    def _auth(self):
        if self.username:
            return (self.username, self.password)
        return None

    def _request(self, method, path, **kwargs):
        if not self.enabled:
            return None
        url = f"{self.base_url}{path}"
        kwargs.setdefault("timeout", 4)
        kwargs.setdefault("auth", self._auth())
        return requests.request(method, url, **kwargs)

    def _source_url(self, ip, rtsp_port):
        credentials = ""
        if self.rtsp_username:
            credentials = quote(self.rtsp_username, safe="")
            if self.rtsp_password:
                credentials += ":" + quote(self.rtsp_password, safe="")
            credentials += "@"

        host = str(ip)
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"

        path = str(self.rtsp_path or "main").strip().lstrip("/")
        path = quote(path, safe="/")
        return f"rtsp://{credentials}{host}:{rtsp_port}/{path}"

    def add_or_update_path(self, cam_id, ip, rtsp_port):
        if not self.enabled:
            return False, "MediaMTX API is disabled"

        encoded_name = quote(cam_id, safe="")
        payload = {
            "source": self._source_url(ip, rtsp_port),
            "rtspTransport": "tcp",
            "sourceOnDemand": False,
        }

        try:
            response = self._request(
                "POST", f"/v3/config/paths/add/{encoded_name}", json=payload
            )
            if response is not None and response.status_code in (200, 201):
                return True, "MediaMTX path created"

            text = response.text if response is not None else ""
            if response is not None and response.status_code == 400 and "already" in text.lower():
                response = self._request(
                    "PATCH", f"/v3/config/paths/patch/{encoded_name}", json=payload
                )
                if response is not None and response.status_code in (200, 204):
                    return True, "MediaMTX path updated"

            message = text[:300] if text else "MediaMTX API request failed"
            logger.warning("MediaMTX path update failed for %s: %s", cam_id, message)
            return False, message
        except requests.RequestException as exc:
            logger.warning("MediaMTX API unreachable for %s: %s", cam_id, exc)
            return False, str(exc)

    def remove_path(self, cam_id):
        if not self.enabled:
            return False, "MediaMTX API is disabled"

        encoded_name = quote(cam_id, safe="")
        try:
            response = self._request(
                "DELETE", f"/v3/config/paths/delete/{encoded_name}"
            )
            if response is not None and response.status_code in (200, 204, 404):
                return True, "MediaMTX path removed"
            return False, response.text[:300] if response is not None else "failed"
        except requests.RequestException as exc:
            logger.warning("MediaMTX API unreachable for %s: %s", cam_id, exc)
            return False, str(exc)

    def is_path_ready(self, cam_id, ttl_seconds=10):
        """Return whether MediaMTX has a live source for this camera path."""
        if not self.enabled:
            return False
        now = time.monotonic()
        cached = self._path_ready_cache.get(cam_id)
        if cached and now - cached[0] < ttl_seconds:
            return cached[1]

        encoded_name = quote(cam_id, safe="")
        ready = False
        try:
            response = self._request("GET", f"/v3/paths/get/{encoded_name}")
            if response is not None and response.status_code == 200:
                ready = bool(response.json().get("ready"))
        except (requests.RequestException, ValueError):
            ready = False
        self._path_ready_cache[cam_id] = (now, ready)
        return ready

    def health(self):
        if not self.enabled:
            return {"status": "disabled", "message": "MediaMTX API URL not configured"}

        started = time.perf_counter()
        try:
            response = self._request("GET", "/v3/config/global/get")
            latency = round((time.perf_counter() - started) * 1000, 1)
            if response is not None and response.status_code == 200:
                return {"status": "ok", "latency_ms": latency}
            return {
                "status": "error",
                "latency_ms": latency,
                "message": (
                    f"HTTP {response.status_code}" if response is not None else "no response"
                ),
            }
        except requests.RequestException as exc:
            return {"status": "error", "message": str(exc)}


mediamtx_service = MediaMTXService()
