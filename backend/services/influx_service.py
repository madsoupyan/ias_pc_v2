import logging
import math
import time
from bisect import bisect_right
from datetime import datetime, timedelta, timezone

from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

from config import Config

logger = logging.getLogger(__name__)

MEASUREMENT = "people_counting"

RANGE_DURATIONS = {
    "5min": timedelta(minutes=5),
    "30min": timedelta(minutes=30),
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "12h": timedelta(hours=12),
    "24h": timedelta(hours=24),
    "1d": timedelta(days=1),
    "2d": timedelta(days=2),
    "5d": timedelta(days=5),
    "7d": timedelta(days=7),
    "1w": timedelta(days=7),
    "30d": timedelta(days=30),
    "1m": timedelta(days=30),
    "90d": timedelta(days=90),
    "6m": timedelta(days=180),
    "1y": timedelta(days=365),
    "365d": timedelta(days=365),
}

MAX_CUSTOM_RANGE = timedelta(days=366)

WINDOW_SECONDS = {
    "1s": 1,
    "5s": 5,
    "15s": 15,
    "1m": 60,
    "5m": 300,
    "10m": 600,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "2h": 7200,
    "6h": 21600,
    "1d": 86400,
    "1w": 604800,
    "30d": 2592000,
}

# Event-driven cameras may not report for long periods. When a selected range
# contains no samples, fall back to the latest snapshot within this lookback so
# occupancy does not incorrectly drop to zero just because the camera is idle.
SNAPSHOT_LOOKBACK = timedelta(days=30)


class InfluxServiceError(Exception):
    """Raised when InfluxDB cannot be reached or a query fails."""


def _iso(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _window_for(duration):
    seconds = duration.total_seconds()
    if seconds <= 5 * 60:
        return "5s"
    if seconds <= 15 * 60:
        return "15s"
    if seconds <= 60 * 60:
        return "1m"
    if seconds <= 6 * 60 * 60:
        return "5m"
    if seconds <= 12 * 60 * 60:
        return "10m"
    if seconds <= 24 * 60 * 60:
        return "15m"
    if seconds <= 2 * 24 * 60 * 60:
        return "30m"
    if seconds <= 5 * 24 * 60 * 60:
        return "1h"
    if seconds <= 7 * 24 * 60 * 60:
        return "2h"
    if seconds <= 31 * 24 * 60 * 60:
        return "6h"
    if seconds <= 180 * 24 * 60 * 60:
        return "1d"
    if seconds <= 365 * 24 * 60 * 60:
        return "1w"
    return "30d"


def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _sum_deltas(values):
    """Sum positive deltas in a cumulative counter.

    A negative delta means the camera counter was reset, so the new value is
    treated as the count since the reset. The first sample is only a baseline
    and is not counted as traffic inside the requested window.
    """
    total = 0.0
    previous = None
    for value in values:
        if previous is not None:
            delta = value - previous
            if delta >= 0:
                total += delta
            else:
                total += value
        previous = value
    return total


def _sum_deltas_in_range(points, start):
    """Sum counter deltas whose observation timestamp is inside the range.

    ``points`` includes a lookback sample before ``start`` so the first
    crossing after the range boundary can be counted against a baseline.
    """
    total = 0.0
    previous = None
    for timestamp, value in points:
        if previous is not None:
            delta = value - previous
            if delta < 0:
                delta = value
            if delta > 0 and timestamp >= start:
                total += delta
        previous = value
    return total


class InfluxService:
    def __init__(self):
        self.url = Config.INFLUX_URL
        self.token = Config.INFLUX_TOKEN
        self.org = Config.INFLUX_ORG
        self.bucket = Config.INFLUX_BUCKET
        self.timeout_ms = Config.INFLUX_TIMEOUT_MS
        self.client = InfluxDBClient(
            url=self.url,
            token=self.token,
            org=self.org,
            timeout=self.timeout_ms,
        )
        self.query_api = self.client.query_api()
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

    def _range(self, start, stop):
        return f'start: time(v: "{_iso(start)}"), stop: time(v: "{_iso(stop)}")'

    def _field_filter(self, fields):
        clauses = " or ".join(f'r["_field"] == "{field}"' for field in fields)
        return f"({clauses})"

    def _query_records(self, start, stop, fields, aggregate_window=None):
        aggregate = ""
        if aggregate_window:
            aggregate = (
                f'|> aggregateWindow(every: {aggregate_window}, fn: last, '
                "createEmpty: false)\n  "
            )

        query = f'''
from(bucket: "{self.bucket}")
  |> range({self._range(start, stop)})
  |> filter(fn: (r) => r["_measurement"] == "{MEASUREMENT}")
  |> filter(fn: (r) => {self._field_filter(fields)})
  {aggregate}|> keep(columns: ["_time", "_value", "_field", "device", "mac_address", "sn", "line_number", "cam_id"])
  |> sort(columns: ["_time"])
'''
        try:
            return self.query_api.query(org=self.org, query=query)
        except Exception as exc:
            logger.exception("InfluxDB query failed")
            raise InfluxServiceError(str(exc))

    @staticmethod
    def _identity(record):
        """Return a stable camera identity.

        Prefer serial/MAC because old records may not have a cam_id tag, while
        the display name can change. Never use the per-detection-line tag for
        aggregation: Milesight sends the same camera-wide counters once per
        line, so summing lines would double-count traffic.
        """
        values = record.values
        for key in ("sn", "mac_address", "cam_id", "device"):
            value = values.get(key)
            if value is not None and str(value).strip():
                identity = str(value).strip()
                return identity.lower() if key == "mac_address" else identity
        return "unknown"

    def _collect_series(self, tables, fields):
        series = {}
        allowed = set(fields)
        for table in tables:
            for record in table.records:
                field = record.get_field()
                if field not in allowed:
                    continue
                value = _as_float(record.get_value())
                timestamp = record.get_time()
                if value is None or timestamp is None:
                    continue
                device = self._identity(record)
                key = (device, field)
                series.setdefault(key, []).append((timestamp, value))

        # Collapse duplicate notifications for the same camera/field/time.
        # Taking the greatest cumulative counter is safe because counters only
        # increase (apart from an explicit reset).
        for key, points in series.items():
            points.sort(key=lambda item: item[0])
            deduped = []
            for timestamp, value in points:
                if deduped and deduped[-1][0] == timestamp:
                    if value > deduped[-1][1]:
                        deduped[-1] = (timestamp, value)
                else:
                    deduped.append((timestamp, value))
            series[key] = deduped
        return series

    def _query_totals(self, start, stop):
        fields = ["human_in", "human_out"]
        tables = self._query_records(start - SNAPSHOT_LOOKBACK, stop, fields)
        series = self._collect_series(tables, fields)

        by_field = {"human_in": 0.0, "human_out": 0.0}
        by_device = {}
        records = []

        for (device, field), points in series.items():
            total = _sum_deltas_in_range(points, start)
            by_field[field] = by_field.get(field, 0.0) + total
            device_entry = by_device.setdefault(
                device, {"device": device, "in": 0.0, "out": 0.0}
            )
            if field == "human_in":
                device_entry["in"] += total
            else:
                device_entry["out"] += total
            records.append(
                {
                    "device": device,
                    "line": "all",
                    "field": field,
                    "value": int(round(total)),
                }
            )

        devices = []
        for entry in by_device.values():
            devices.append(
                {
                    "device": entry["device"],
                    "in": int(round(entry["in"])),
                    "out": int(round(entry["out"])),
                }
            )
        devices.sort(key=lambda item: item["device"])

        return {
            "by_field": {key: int(round(value)) for key, value in by_field.items()},
            "devices": devices,
            "records": records,
        }

    @staticmethod
    def _snapshot_from_series(series, start, stop):
        """Build range-aware occupancy and traffic snapshots.

        ``occupancy`` is the occupancy at the end of the selected range (with
        a lookback fallback when the camera has been idle). ``occupancy_peak``
        and ``occupancy_avg`` describe the samples inside the range.
        """
        capacity_series = {}
        traffic_series = {}
        for (device, field), points in series.items():
            ordered = sorted(points, key=lambda item: item[0])
            if field == "human_capacity":
                capacity_series[device] = ordered
            elif field == "human_sum":
                traffic_series[device] = ordered

        capacity_times = {
            device: [point[0] for point in points]
            for device, points in capacity_series.items()
        }
        traffic_times = {
            device: [point[0] for point in points]
            for device, points in traffic_series.items()
        }

        def last_value(points, times, timestamp):
            index = bisect_right(times, timestamp)
            return points[index - 1][1] if index else None

        occupancy_end = 0.0
        for device, points in capacity_series.items():
            value = last_value(points, capacity_times[device], stop)
            if value is not None:
                occupancy_end += value

        traffic_end = 0.0
        for device, points in traffic_series.items():
            value = last_value(points, traffic_times[device], stop)
            if value is not None:
                traffic_end += value

        range_timestamps = sorted(
            {
                timestamp
                for points in capacity_series.values()
                for timestamp, _ in points
                if start <= timestamp <= stop
            }
        )

        occupancy_values = []
        for timestamp in range_timestamps:
            total = 0.0
            for device, points in capacity_series.items():
                value = last_value(points, capacity_times[device], timestamp)
                if value is not None:
                    total += value
            occupancy_values.append(total)

        return {
            # Milesight calls the current number of people inside "capacity".
            "occupancy": int(round(occupancy_end)),
            "occupancy_peak": (
                int(round(max(occupancy_values))) if occupancy_values else None
            ),
            "occupancy_avg": (
                int(round(sum(occupancy_values) / len(occupancy_values)))
                if occupancy_values
                else None
            ),
            "occupancy_samples": len(occupancy_values),
            # "sum" is total in + out traffic, not occupancy.
            "traffic": int(round(traffic_end)),
        }

    def _query_latest_snapshot(self, start, stop):
        fields = ["human_sum", "human_capacity"]
        tables = self._query_records(start - SNAPSHOT_LOOKBACK, stop, fields)
        series = self._collect_series(tables, fields)
        return self._snapshot_from_series(series, start, stop)

    @staticmethod
    def _bucket_time_series(deltas, start, stop, window):
        """Place counter deltas into a complete, evenly spaced bucket grid.

        Returning zero-valued buckets as well as non-zero ones makes the chart
        use a real range-length x-axis instead of spreading sparse events
        evenly across the chart.
        """
        seconds = WINDOW_SECONDS.get(window, 60)
        span = max(0.0, (stop - start).total_seconds())
        count = max(1, int(span // seconds) + 1)
        buckets = {}

        for timestamp, field, value in deltas:
            offset = (timestamp - start).total_seconds()
            if offset < 0:
                continue
            index = min(int(offset // seconds), count - 1)
            key = (index, field)
            buckets[key] = buckets.get(key, 0.0) + value

        result = []
        for index in range(count):
            # Label the final partial bucket with the range stop so a crossing
            # near "now" is not drawn at the start of the previous bucket.
            timestamp = (
                stop
                if index == count - 1
                else start + timedelta(seconds=index * seconds)
            )
            for field in ("human_in", "human_out"):
                result.append(
                    {
                        "time": timestamp.isoformat(),
                        "field": field,
                        "value": int(round(buckets.get((index, field), 0.0))),
                    }
                )
        return result

    def _query_time_series(self, start, stop, window):
        fields = ["human_in", "human_out"]
        # Query a baseline before the range, but do not aggregate raw counter
        # points away. Event-driven cameras can have very sparse data; a large
        # aggregate window would otherwise collapse the entire range into one
        # baseline point and produce an empty trend graph.
        tables = self._query_records(start - SNAPSHOT_LOOKBACK, stop, fields)

        # Keep each camera/field series separate so counter resets and
        # multiple cameras do not contaminate one another.
        series = self._collect_series(tables, fields)

        deltas = []
        for (_, field), points in series.items():
            previous = None
            for timestamp, value in points:
                if previous is not None:
                    delta = value - previous
                    if delta < 0:
                        delta = value
                    if delta > 0 and timestamp >= start:
                        deltas.append((timestamp, field, delta))
                previous = value

        return self._bucket_time_series(deltas, start, stop, window)

    def write_people_count(self, tags, fields, timestamp=None):
        point = Point(MEASUREMENT)
        for key, value in (tags or {}).items():
            if value is None:
                continue
            value = str(value).strip()
            if value:
                point.tag(str(key), value)

        written = 0
        for key, value in (fields or {}).items():
            number = _as_float(value)
            if number is None:
                continue
            point.field(str(key), number)
            written += 1

        if written == 0:
            raise ValueError("No numeric fields supplied")

        point.time(timestamp or datetime.now(timezone.utc))
        try:
            self.write_api.write(bucket=self.bucket, record=point)
        except Exception as exc:
            logger.exception("InfluxDB write failed")
            raise InfluxServiceError(str(exc))

    def query_analytics(self, range_param="1h", start_custom=None, end_custom=None):
        now = datetime.now(timezone.utc)

        if range_param == "custom":
            if not start_custom or not end_custom:
                raise ValueError("Custom range requires start and end")
            start = start_custom
            stop = end_custom
            if stop <= start:
                raise ValueError("End time must be after start time")
            duration = stop - start
            if duration > MAX_CUSTOM_RANGE:
                raise ValueError("Custom range cannot exceed 366 days")
        else:
            duration = RANGE_DURATIONS.get(range_param)
            if duration is None:
                raise ValueError("Invalid range")
            stop = now
            start = now - duration

        previous_start = start - duration
        previous_stop = stop - duration
        window = _window_for(duration)

        current = self._query_totals(start, stop)
        previous = self._query_totals(previous_start, previous_stop)
        snapshot = self._query_latest_snapshot(start, stop)
        time_series = self._query_time_series(start, stop, window)

        current_in = current["by_field"].get("human_in", 0)
        previous_in = previous["by_field"].get("human_in", 0)

        if previous_in > 0:
            rate = ((current_in - previous_in) / previous_in) * 100
        else:
            rate = 100.0 if current_in > 0 else 0.0

        return {
            "range": range_param,
            "start": start.isoformat(),
            "stop": stop.isoformat(),
            "window": window,
            "totals": {
                "in": current_in,
                "out": current["by_field"].get("human_out", 0),
                # Backwards-compatible "sum" is total in + out traffic.
                "sum": snapshot["traffic"],
                "occupancy": snapshot["occupancy"],
                "occupancy_peak": snapshot["occupancy_peak"],
                "occupancy_avg": snapshot["occupancy_avg"],
                "occupancy_samples": snapshot["occupancy_samples"],
                "capacity": 0,
                "traffic": snapshot["traffic"],
            },
            "increase_rate": round(rate, 1),
            "records": current["records"],
            "device_totals": current["devices"],
            "time_series": time_series,
        }

    def health(self):
        started = time.perf_counter()
        try:
            healthy = bool(self.client.ping())
            latency = round((time.perf_counter() - started) * 1000, 1)
            if healthy:
                return {"status": "ok", "latency_ms": latency}
            return {"status": "error", "latency_ms": latency, "message": "ping failed"}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}

    def close(self):
        try:
            self.client.close()
        except Exception:
            pass


influx_service = InfluxService()
