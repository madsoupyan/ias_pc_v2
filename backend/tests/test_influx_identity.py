from datetime import datetime, timedelta, timezone

from services.influx_service import (
    InfluxService,
    _sum_deltas,
    _sum_deltas_in_range,
)


class FakeRecord:
    def __init__(self, timestamp, field, value, **tags):
        self._timestamp = timestamp
        self._field = field
        self._value = value
        self.values = {"_time": timestamp, "_field": field, **tags}

    def get_time(self):
        return self._timestamp

    def get_field(self):
        return self._field

    def get_value(self):
        return self._value


class FakeTable:
    def __init__(self, records):
        self.records = records


def service_without_client():
    return object.__new__(InfluxService)


def test_identity_prefers_serial_over_display_name_and_line():
    record = FakeRecord(
        datetime(2026, 11, 5, 1, 50, tzinfo=timezone.utc),
        "human_in",
        1200,
        sn="40562611CJ798909",
        mac_address="1c:c3:16:55:c0:e2",
        cam_id="cam1",
        device="Network Camera",
        line_number="0",
    )
    assert service_without_client()._identity(record) == "40562611CJ798909"


def test_time_series_buckets_include_empty_ranges():
    start = datetime(2026, 11, 5, 1, 50, tzinfo=timezone.utc)
    stop = start + timedelta(minutes=3)
    deltas = [
        (start + timedelta(seconds=30), "human_in", 1),
        (start + timedelta(minutes=2, seconds=30), "human_out", 2),
    ]
    result = InfluxService._bucket_time_series(deltas, start, stop, "1m")
    assert len(result) == 8
    assert sum(item["value"] for item in result if item["field"] == "human_in") == 1
    assert sum(item["value"] for item in result if item["field"] == "human_out") == 2
    assert any(item["value"] == 0 for item in result)
    assert result[-1]["time"] == stop.isoformat()


def test_sum_deltas_in_range_counts_first_delta_against_baseline():
    start = datetime(2026, 11, 5, 1, 50, tzinfo=timezone.utc)
    points = [
        (start, 100),
        (start + timedelta(minutes=10), 105),
        (start + timedelta(minutes=20), 103),
    ]
    # 5 entries after the baseline, then a reset from 105 to 103: the
    # post-reset value itself is treated as traffic (5 + 103).
    assert _sum_deltas_in_range(points, start + timedelta(minutes=5)) == 108


def test_collect_series_deduplicates_camera_wide_line_notifications():
    first = datetime(2026, 11, 5, 1, 50, tzinfo=timezone.utc)
    second = datetime(2026, 11, 5, 1, 51, tzinfo=timezone.utc)
    tables = [
        FakeTable(
            [
                FakeRecord(first, "human_in", 1200, sn="SN1", line_number="0"),
                FakeRecord(first, "human_in", 1200, sn="SN1", line_number="1"),
                FakeRecord(second, "human_in", 1201, sn="SN1", line_number="0"),
                FakeRecord(second, "human_in", 1201, sn="SN1", line_number="1"),
            ]
        )
    ]
    series = service_without_client()._collect_series(tables, ["human_in"])
    points = series[("SN1", "human_in")]
    assert [value for _, value in points] == [1200, 1201]
    assert _sum_deltas([value for _, value in points]) == 1
