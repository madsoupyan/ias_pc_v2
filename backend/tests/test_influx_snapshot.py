from datetime import datetime, timedelta, timezone

from services.influx_service import InfluxService


def _at(minutes):
    return datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(minutes=minutes)


def test_snapshot_metrics_are_range_aware_and_aggregate_devices():
    series = {
        ("cam1", "human_capacity"): [(_at(0), 100), (_at(10), 110), (_at(20), 120)],
        ("cam1", "human_sum"): [(_at(0), 200), (_at(10), 220), (_at(20), 240)],
        ("cam2", "human_capacity"): [(_at(5), 50), (_at(15), 60)],
        ("cam2", "human_sum"): [(_at(5), 100), (_at(15), 120)],
    }

    result = InfluxService._snapshot_from_series(series, _at(0), _at(25))

    assert result["occupancy"] == 180
    assert result["traffic"] == 360
    assert result["occupancy_peak"] == 180
    assert result["occupancy_avg"] == 152
    assert result["occupancy_samples"] == 5


def test_snapshot_falls_back_to_last_known_value_when_range_is_empty():
    series = {
        ("cam1", "human_capacity"): [(_at(0), 100)],
        ("cam1", "human_sum"): [(_at(0), 200)],
    }

    result = InfluxService._snapshot_from_series(series, _at(10), _at(20))

    assert result["occupancy"] == 100
    assert result["traffic"] == 200
    assert result["occupancy_peak"] is None
    assert result["occupancy_avg"] is None
    assert result["occupancy_samples"] == 0
