import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func

from extensions import db, limiter
from models import Camera, Event
from services.influx_service import InfluxServiceError, influx_service
from utils.auth import require_ingest_token
from utils.validation import normalize_mac

logger = logging.getLogger(__name__)

ingest_bp = Blueprint("ingest", __name__)

ENTRY_KEYS = ["human_in", "humanin", "in", "entry", "entries", "people_in"]
EXIT_KEYS = ["human_out", "humanout", "out", "exit", "exits", "people_out"]
CAPACITY_KEYS = ["human_capacity", "humancapacity", "capacity"]
SUM_KEYS = ["human_sum", "humansum", "sum", "occupancy", "current_occupancy"]
DEVICE_KEYS = ["device", "device_name", "device_id", "camera", "camera_id"]
SN_KEYS = ["sn", "serial", "serial_number", "device_sn"]
MAC_KEYS = ["mac", "mac_address", "macaddress"]
LINE_KEYS = ["line", "line_number", "line_no"]
TIME_KEYS = ["timestamp", "time", "datetime", "event_time"]

def _normalize_keys(data):
    normalized = {}
    for key, value in data.items():
        name = str(key).strip().lower().replace("-", "_").replace(" ", "_")
        normalized[name] = value
    return normalized

def _pick(data, keys):
    for key in keys:
        if key in data and data[key] is not None:
            return data[key]
    return None

def _clean(value):
    if value is None:
        return None
    text = str(value).strip()
    return text or None

def _number(value):
    if value is None or isinstance(value, (dict, list)):
        return 0.0
    if isinstance(value, bool):
        return float(value)
    text = str(value).replace(",", "").strip()
    if not text:
        return 0.0
    try:
        return float(text)
    except (TypeError, ValueError):
        return 0.0

def _camera_timezone():
    """Timezone used for camera timestamps that have no UTC offset."""
    name = current_app.config.get("INGEST_TIMEZONE", "UTC")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning("Invalid INGEST_TIMEZONE %r; falling back to UTC", name)
        return timezone.utc

def _event_time(value):
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)):
        number = float(value)
        if number > 1e12:
            number /= 1000.0
        try:
            return datetime.fromtimestamp(number, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return datetime.now(timezone.utc)
    else:
        text = str(value).strip()
        try:
            number = float(text)
            return _event_time(number)
        except ValueError:
            pass
        raw = text[:-1] + "+00:00" if text.endswith("Z") else text
        try:
            parsed = datetime.fromisoformat(raw)
        except ValueError:
            return datetime.now(timezone.utc)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_camera_timezone())
    return parsed.astimezone(timezone.utc)

def _find_camera(device, sn, mac):
    if sn:
        camera = Camera.query.filter(Camera.device_sn == sn).first()
        if camera:
            return camera
    if mac:
        camera = Camera.query.filter(func.lower(Camera.mac_address) == mac.lower()).first()
        if camera:
            return camera
    if device:
        camera = Camera.query.filter(
            (Camera.cam_id == device)
            | (Camera.name == device)
            | (Camera.ip == device)
            | (Camera.device_sn == device)
        ).first()
        if camera:
            return camera
    return None

def _parse_region_data(text):
    if not text or not isinstance(text, str):
        return None
    import re
    match = re.search(r'Region(\d+)\s*(?:ID)?:\s*\d+/(\d+)s|\s*Stay:\s*(\d+)', text)
    if not match:
        match = re.search(r'Region(\d+)\s+(\d+)s', text)
    if match:
        region_id = int(match.group(1))
        if match.group(2):
            duration = int(match.group(2))
        elif match.group(3):
            duration = int(match.group(3))
        else:
            duration = int(match.group(2))
        return region_id, duration
    return None

def _process_entry(entry):
    data = _normalize_keys(entry)

    device = _clean(_pick(data, DEVICE_KEYS))
    sn = _clean(_pick(data, SN_KEYS))
    mac_raw = _clean(_pick(data, MAC_KEYS))
    mac = None
    if mac_raw:
        try:
            mac = normalize_mac(mac_raw)
        except ValueError:
            mac = mac_raw.lower()

    line = _clean(_pick(data, LINE_KEYS)) or "1"
    raw_in = _pick(data, ENTRY_KEYS)
    raw_out = _pick(data, EXIT_KEYS)
    raw_capacity = _pick(data, CAPACITY_KEYS)
    raw_sum = _pick(data, SUM_KEYS)

    human_in = _number(raw_in) if raw_in is not None else None
    human_out = _number(raw_out) if raw_out is not None else None
    human_capacity = _number(raw_capacity) if raw_capacity is not None else None
    human_sum = _number(raw_sum) if raw_sum is not None else None
    event_time = _event_time(_pick(data, TIME_KEYS))

    camera = _find_camera(device, sn, mac)

    # Process regional people counting data
    length_stay = _clean(_pick(data, ["lengthstay"]))
    stay = _clean(_pick(data, ["stay"]))

    if camera and (length_stay or stay):
        region_data = None
        if length_stay:
            region_data = _parse_region_data(length_stay)
        elif stay:
            region_data = _parse_region_data(stay)

        if region_data:
            region_id, dwell_seconds = region_data
            if 1 <= region_id <= 4:
                region_name_field = f"region_{region_id}_name"
                if not getattr(camera, region_name_field):
                    setattr(camera, region_name_field, f"Region {region_id}")

                if not camera.region_count:
                    camera.region_count = region_id

                dwell_field = f"region_{region_id}_dwell"
                setattr(camera, dwell_field, dwell_seconds)

                people_field = f"region_{region_id}_people"
                current = getattr(camera, people_field) or 0
                setattr(camera, people_field, current + 1)

    tags = {
        "device": device or "",
        "sn": sn or "",
        "mac_address": mac or "",
        "line_number": line,
    }
    if camera:
        tags["cam_id"] = camera.cam_id

    fields = {}
    if human_in is not None:
        fields["human_in"] = human_in
    if human_out is not None:
        fields["human_out"] = human_out
    if human_capacity is not None:
        fields["human_capacity"] = human_capacity
    if human_sum is not None:
        fields["human_sum"] = human_sum

    # Check if payload contains any people-counting fields
    # Check if payload contains any people-counting fields
    if not fields:
        # Check if payload contains regional people-counting data
        if not (length_stay or stay):
            raise ValueError("Payload does not contain any people-counting fields")

    # Process regional people-counting data for InfluxDB if no traditional fields
    if not fields and (length_stay or stay) and camera:
        # Create minimal fields for regional data processing
        region_fields = {}
        # We can add regional-specific fields here if needed
        influx_service.write_people_count(tags, region_fields, timestamp=event_time)
    else:
        influx_service.write_people_count(tags, fields, timestamp=event_time)

    if camera:
        if sn and not camera.device_sn:
            camera.device_sn = sn
        if mac and not camera.mac_address:
            camera.mac_address = mac

    if camera:
        if sn and not camera.device_sn:
            camera.device_sn = sn
        if mac and not camera.mac_address:
            camera.mac_address = mac

    return {
        "camera": camera,
        "human_in": human_in,
        "human_out": human_out,
        "human_capacity": human_capacity,
        "human_sum": human_sum,
        "line": line,
        "device": device,
        "event_time": event_time,
    }

def _delta(previous, current, had_data):
    if not had_data:
        return 0
    if current >= previous:
        return current - previous
    return current

def _payload_entries(data):
    base = {key: value for key, value in data.items() if key != "lines"}
    lines = data.get("lines")
    if isinstance(lines, list):
        entries = []
        for line in lines:
            if isinstance(line, dict):
                merged = dict(base)
                merged.update(line)
                entries.append(merged)
        if entries:
            return entries
    return [data]

def _update_cameras(results):
    grouped = {}
    for result in results:
        camera = result["camera"]
        if not camera:
            continue
        aggregate = grouped.setdefault(
            camera.id,
            {
                "camera": camera,
                "entry": None,
                "exit": None,
                "occupancy": None,
            },
        )
        if result["human_in"] is not None:
            aggregate["entry"] = (aggregate["entry"] or 0.0) + result["human_in"]
        if result["human_out"] is not None:
            aggregate["exit"] = (aggregate["exit"] or 0.0) + result["human_out"]
        if result["human_capacity"] is not None:
            aggregate["occupancy"] = (
                (aggregate["occupancy"] or 0.0) + result["human_capacity"]
            )

    for aggregate in grouped.values():
        camera = aggregate["camera"]
        had_data = camera.last_seen is not None

        entry = (
            int(round(aggregate["entry"]))
            if aggregate["entry"] is not None
            else (camera.entry or 0)
        )
        exit_count = (
            int(round(aggregate["exit"]))
            if aggregate["exit"] is not None
            else (camera.exit or 0)
        )
        occupancy = (
            int(round(aggregate["occupancy"]))
            if aggregate["occupancy"] is not None
            else (camera.occupancy or 0)
        )

        delta_in = (
            _delta(camera.entry or 0, entry, had_data)
            if aggregate["entry"] is not None
            else 0
        )
        delta_out = (
            _delta(camera.exit or 0, exit_count, had_data)
            if aggregate["exit"] is not None
            else 0
        )

        camera.entry = entry
        camera.exit = exit_count
        camera.occupancy = occupancy
        camera.last_seen = datetime.utcnow()

        if delta_in > 0:
            db.session.add(
                Event(
                    camera_id=camera.id,
                    cam_id=camera.cam_id,
                    event_type="entry",
                    count=delta_in,
                    message=(
                        f"{camera.name}: {delta_in} "
                        f"{'person' if delta_in == 1 else 'people'} entered"
                    ),
                )
            )
        if delta_out > 0:
            db.session.add(
                Event(
                    camera_id=camera.id,
                    cam_id=camera.cam_id,
                    event_type="exit",
                    count=delta_out,
                    message=(
                        f"{camera.name}: {delta_out} "
                        f"{'person' if delta_out == 1 else 'people'} exited"
                    ),
                )
            )

    db.session.commit()

@ingest_bp.route("/milesight", methods=["POST"])
@ingest_bp.route("/api/v1/ingest/milesight", methods=["POST"])
@limiter.limit(lambda: current_app.config.get("INGEST_RATE_LIMIT", "240 per minute"))
@require_ingest_token
def ingest_people_count():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "invalid_json", "message": "A JSON object is required"}), 400

    entries = _payload_entries(data)
    results = []
    try:
        for entry in entries:
            results.append(_process_entry(entry))
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400
    except InfluxServiceError:
        return (
            jsonify(
                {
                    "error": "influx_unavailable",
                    "message": "Data storage is temporarily unavailable; retry later",
                }
            ),
            503,
        )
    except Exception:
        logger.exception("Failed to process people-counting payload")
        return jsonify({"error": "internal_error", "message": "Failed to process payload"}), 500

    _update_cameras(results)

    matched = sorted(
        {
            result["camera"].cam_id
            for result in results
            if result["camera"] is not None
        }
    )
    return (
        jsonify(
            {
                "status": "ok",
                "accepted": len(results),
                "cameras": matched,
            }
        ),
        202,
    )