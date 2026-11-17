import ipaddress
import re
from datetime import datetime, timezone

CAM_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,49}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{3,80}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAC_RE = re.compile(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$")


def clean_string(value, max_length=255, default=None):
    if value is None:
        return default
    value = str(value).strip()
    if not value:
        return default
    return value[:max_length]


def validate_cam_id(value):
    value = clean_string(value, 50)
    if not value or not CAM_ID_RE.match(value):
        raise ValueError(
            "Camera ID must be 1-50 characters and contain only letters, numbers, hyphens and underscores"
        )
    return value


def validate_username(value):
    value = clean_string(value, 80)
    if not value or not USERNAME_RE.match(value):
        raise ValueError(
            "Username must be 3-80 characters and contain only letters, numbers, dots, hyphens and underscores"
        )
    return value


def validate_password(value):
    value = str(value or "")
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if len(value) > 200:
        raise ValueError("Password must be at most 200 characters long")
    return value


def validate_email(value):
    value = clean_string(value, 120)
    if not value or value == "—":
        return "—"
    if not EMAIL_RE.match(value):
        raise ValueError("Invalid email address")
    return value


def validate_ip(value):
    value = clean_string(value, 50)
    if not value:
        raise ValueError("Camera IP address is required")
    try:
        ipaddress.ip_address(value)
    except ValueError:
        raise ValueError("Invalid camera IP address")
    return value


def normalize_mac(value):
    if value is None:
        return None
    value = str(value).strip().lower().replace("-", ":")
    if not value:
        return None
    if not MAC_RE.match(value):
        raise ValueError("Invalid MAC address")
    return value


def parse_iso_datetime(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        raw = str(value).strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            raise ValueError("Invalid date/time value")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_int(value, default=None, min_value=None, max_value=None):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    if min_value is not None and parsed < min_value:
        return default
    if max_value is not None and parsed > max_value:
        return default
    return parsed


def parse_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on", "active", "enabled")
