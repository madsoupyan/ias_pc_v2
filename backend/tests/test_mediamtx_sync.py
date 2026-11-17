from services.mediamtx_service import mediamtx_service
from services.mediamtx_sync import sync_camera_paths


def test_sync_registers_enabled_cameras(app, camera, monkeypatch):
    calls = []

    monkeypatch.setattr(mediamtx_service, "base_url", "http://mediamtx-test:9997")
    monkeypatch.setattr(
        mediamtx_service,
        "add_or_update_path",
        lambda cam_id, ip, rtsp_port: (
            calls.append((cam_id, ip, rtsp_port)) or (True, "MediaMTX path created")
        ),
    )

    assert sync_camera_paths() is True
    assert calls == [("cam-01", "192.168.0.105", 554)]


def test_sync_skips_disabled_mediamtx(app, camera, monkeypatch):
    calls = []
    monkeypatch.setattr(mediamtx_service, "base_url", "")
    monkeypatch.setattr(
        mediamtx_service,
        "add_or_update_path",
        lambda *args, **kwargs: calls.append(args) or (True, "ok"),
    )

    assert sync_camera_paths() is True
    assert calls == []
