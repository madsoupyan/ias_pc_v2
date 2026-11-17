import csv
import io
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import jwt_required

from models import Camera
from services.influx_service import InfluxServiceError, influx_service
from utils.validation import parse_iso_datetime

reports_bp = Blueprint("reports", __name__)

REPORT_TYPES = {"daily", "weekly", "monthly", "yearly", "custom"}


def _window(report_type, start_raw, end_raw):
    now = datetime.now(timezone.utc)

    if report_type == "custom":
        start = parse_iso_datetime(start_raw)
        stop = parse_iso_datetime(end_raw)
        if not start or not stop:
            raise ValueError("Custom report requires start and end timestamps")
        return start, stop

    if report_type == "daily":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif report_type == "weekly":
        start = (now - timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
    elif report_type == "monthly":
        start = (now - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0)
    elif report_type == "yearly":
        start = (now - timedelta(days=365)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        raise ValueError("Invalid report type")

    return start, now


def _csv_cell(value):
    """Prevent spreadsheet formula injection in exported report cells."""
    text = str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _camera_rows(device_totals):
    cameras = Camera.query.order_by(Camera.name.asc()).all()
    rows = []
    used_devices = set()

    for camera in cameras:
        keys = {
            value
            for value in (
                camera.cam_id,
                camera.name,
                camera.device_sn,
                camera.mac_address,
            )
            if value
        }
        entry = 0
        exit_count = 0
        for device in device_totals:
            if device.get("device") in keys:
                entry += int(device.get("in", 0))
                exit_count += int(device.get("out", 0))
                used_devices.add(device.get("device"))
        rows.append(
            {
                "cam_id": camera.cam_id,
                "name": camera.name,
                "entry": entry,
                "exit": exit_count,
                "occupancy": camera.occupancy or 0,
                "mapped": True,
            }
        )

    for device in device_totals:
        name = device.get("device")
        if name in used_devices:
            continue
        rows.append(
            {
                "cam_id": name,
                "name": "Unmapped device",
                "entry": int(device.get("in", 0)),
                "exit": int(device.get("out", 0)),
                "occupancy": 0,
                "mapped": False,
            }
        )

    return rows


@reports_bp.route("/reports", methods=["GET"])
@jwt_required()
def generate_report():
    report_type = str(request.args.get("type", "monthly")).strip().lower()
    if report_type not in REPORT_TYPES:
        return jsonify({"error": "invalid_request", "message": "Invalid report type"}), 400

    try:
        start, stop = _window(
            report_type, request.args.get("start"), request.args.get("end")
        )
        data = influx_service.query_analytics(
            range_param="custom", start_custom=start, end_custom=stop
        )
    except ValueError as exc:
        return jsonify({"error": "invalid_request", "message": str(exc)}), 400
    except InfluxServiceError:
        return (
            jsonify(
                {
                    "error": "influx_unavailable",
                    "message": "Analytics storage is temporarily unavailable",
                }
            ),
            503,
        )

    data.setdefault("totals", {})["capacity"] = Camera.configured_capacity_total()
    rows = _camera_rows(data.get("device_totals", []))
    report = {
        "type": report_type,
        "period": {
            "start": start.isoformat(),
            "stop": stop.isoformat(),
            "label": f"{start.strftime('%d %b %Y %H:%M')} - {stop.strftime('%d %b %Y %H:%M')} UTC",
        },
        "totals": data.get("totals", {}),
        "increase_rate": data.get("increase_rate", 0),
        "cameras": rows,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    if str(request.args.get("format", "json")).lower() == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Camera ID", "Camera Name", "Entry", "Exit", "Occupancy"])
        for row in rows:
            writer.writerow(
                [
                    _csv_cell(row["cam_id"]),
                    _csv_cell(row["name"]),
                    row["entry"],
                    row["exit"],
                    row["occupancy"],
                ]
            )
        writer.writerow([])
        writer.writerow(["Total In", report["totals"].get("in", 0)])
        writer.writerow(["Total Out", report["totals"].get("out", 0)])
        writer.writerow(["Occupancy", report["totals"].get("occupancy", 0)])
        writer.writerow(["Total Traffic", report["totals"].get("traffic", 0)])
        writer.writerow(["Increase Rate", f"{report['increase_rate']}%"])
        filename = f"people-counting-{report_type}-{start.strftime('%Y%m%d')}.csv"
        return Response(
            output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return jsonify(report), 200
