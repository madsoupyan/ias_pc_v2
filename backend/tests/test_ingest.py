import pytest

from services.influx_service import influx_service

TOKEN_HEADER = {"X-Ingest-Token": "test-ingest-token"}


@pytest.fixture()
def recorded_writes(monkeypatch):
    calls = []

    def fake_write(tags, fields, timestamp=None):
        calls.append({"tags": tags, "fields": fields, "timestamp": timestamp})

    monkeypatch.setattr(influx_service, "write_people_count", fake_write)
    return calls


def test_ingest_requires_token(client, camera, recorded_writes):
    response = client.post(
        "/milesight",
        json={"device": "SN123456", "Human In": 10},
    )
    assert response.status_code == 401
    assert recorded_writes == []


def test_ingest_accepts_token_in_query_string(client, camera, recorded_writes):
    response = client.post(
        "/milesight?token=test-ingest-token",
        json={"device": "SN123456", "Human In": 10},
    )
    assert response.status_code == 202

def test_ingest_interprets_naive_camera_time_in_configured_timezone(
    client, camera, recorded_writes
):
    response = client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={
            "device": "SN123456",
            "Human In": 10,
            "timestamp": "2026-11-05 09:50:02",
        },
    )
    assert response.status_code == 202
    assert recorded_writes[0]["timestamp"].isoformat() == "2026-11-05T01:50:02+00:00"


def test_ingest_deduplicates_camera_wide_lines(client, auth, camera, recorded_writes):
    payload = {
        "device": "SN123456",
        "Human In": 1200,
        "Human Out": 1080,
        "Human Capacity": 120,
        "Human Sum": 2280,
    }
    for line in (0, 1):
        response = client.post(
            "/milesight",
            headers=TOKEN_HEADER,
            json={**payload, "line": line},
        )
        assert response.status_code == 202

    cameras = client.get("/api/v1/cameras", headers=auth).get_json()
    assert cameras[0]["entry"] == 1200
    assert cameras[0]["exit"] == 1080
    assert cameras[0]["occupancy"] == 120
    # Duplicate line notifications must not create events on the first sample.
    events = client.get("/api/v1/events", headers=auth).get_json()
    assert events["total"] == 0


def test_ingest_preserves_configured_max_capacity(client, auth, camera, recorded_writes):
    response = client.put(
        f"/api/v1/cameras/{camera['cam_id']}",
        headers=auth,
        json={"capacity": 120},
    )
    assert response.status_code == 200

    response = client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={
            "device": "SN123456",
            "Human In": 10,
            "Human Out": 4,
            "Human Capacity": 50,
        },
    )
    assert response.status_code == 202

    cameras = client.get("/api/v1/cameras", headers=auth).get_json()
    assert cameras[0]["occupancy"] == 50
    assert cameras[0]["capacity"] == 120


def test_camera_last_seen_is_serialized_with_utc_offset(client, auth, camera, recorded_writes):
    response = client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={"device": "SN123456", "Human In": 10},
    )
    assert response.status_code == 202

    cameras = client.get("/api/v1/cameras", headers=auth).get_json()
    assert cameras[0]["last_seen"].endswith("+00:00")


def test_ingest_accepts_allowlisted_camera_ip_without_token(
    client, app, camera, recorded_writes
):
    app.config["INGEST_ALLOWED_IPS"] = ["192.168.0.105"]
    response = client.post(
        "/milesight",
        json={"device": "SN123456", "Human In": 10},
        environ_base={"REMOTE_ADDR": "192.168.0.105"},
    )
    assert response.status_code == 202
    assert len(recorded_writes) == 1


def test_ingest_rejects_non_allowlisted_camera_ip_without_token(
    client, app, camera, recorded_writes
):
    app.config["INGEST_ALLOWED_IPS"] = ["192.168.0.105"]
    response = client.post(
        "/milesight",
        json={"device": "SN123456", "Human In": 10},
        environ_base={"REMOTE_ADDR": "192.168.0.106"},
    )
    assert response.status_code == 401
    assert recorded_writes == []


def test_ingest_updates_camera_and_creates_events(client, auth, camera, recorded_writes):
    payload = {
        "device": "SN123456",
        "line": 1,
        "Human In": 10,
        "Human Out": 4,
        "Human Capacity": 50,
        "Human Sum": 6,
    }
    response = client.post("/milesight", headers=TOKEN_HEADER, json=payload)
    assert response.status_code == 202
    assert response.get_json()["cameras"] == ["cam-01"]
    assert len(recorded_writes) == 1
    assert recorded_writes[0]["tags"]["cam_id"] == "cam-01"
    assert recorded_writes[0]["fields"]["human_in"] == 10.0

    cameras = client.get("/api/v1/cameras", headers=auth).get_json()
    assert cameras[0]["entry"] == 10
    assert cameras[0]["exit"] == 4
    assert cameras[0]["occupancy"] == 50
    assert cameras[0]["capacity"] == 0
    assert cameras[0]["online"] is True

    # First observation only establishes a baseline.
    events = client.get("/api/v1/events", headers=auth).get_json()
    assert events["total"] == 0

    payload.update({"Human In": 15, "Human Out": 6, "Human Sum": 9})
    response = client.post("/milesight", headers=TOKEN_HEADER, json=payload)
    assert response.status_code == 202

    events = client.get("/api/v1/events", headers=auth).get_json()
    assert events["total"] == 2
    messages = [event["message"] for event in events["events"]]
    assert "FRONT-CAM: 5 people entered" in messages
    assert "FRONT-CAM: 2 people exited" in messages


def test_ingest_handles_counter_reset(client, auth, camera, recorded_writes):
    client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={"device": "SN123456", "Human In": 100, "Human Out": 80},
    )
    client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={"device": "SN123456", "Human In": 3, "Human Out": 1},
    )

    cameras = client.get("/api/v1/cameras", headers=auth).get_json()
    assert cameras[0]["entry"] == 3
    assert cameras[0]["exit"] == 1

    events = client.get("/api/v1/events", headers=auth).get_json()
    assert events["total"] == 2


def test_ingest_rejects_invalid_json(client, camera, recorded_writes):
    response = client.post(
        "/milesight",
        headers={**TOKEN_HEADER, "Content-Type": "application/json"},
        data="not-json",
    )
    assert response.status_code == 400

def test_partial_payload_does_not_reset_other_counters(client, auth, camera, recorded_writes):
    client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={
            "device": "SN123456",
            "Human In": 20,
            "Human Out": 5,
            "Human Sum": 15,
            "Human Capacity": 50,
        },
    )
    client.post(
        "/milesight",
        headers=TOKEN_HEADER,
        json={"device": "SN123456", "Human In": 22},
    )

    cameras = client.get("/api/v1/cameras", headers=auth).get_json()
    assert cameras[0]["entry"] == 22
    assert cameras[0]["exit"] == 5
    assert cameras[0]["occupancy"] == 50
    assert cameras[0]["capacity"] == 0
