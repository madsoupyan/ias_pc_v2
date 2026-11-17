from datetime import datetime, timezone

from flask import current_app

from extensions import db


class Camera(db.Model):
    __tablename__ = "cameras"

    id = db.Column(db.Integer, primary_key=True)
    cam_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    asset_no = db.Column(db.String(80), default="Asset no. 01")
    ip = db.Column(db.String(50), nullable=False)
    device_sn = db.Column(db.String(120), unique=True, nullable=True, index=True)
    mac_address = db.Column(db.String(32), unique=True, nullable=True, index=True)
    rtsp_port = db.Column(db.Integer, default=554)
    enabled = db.Column(db.Boolean, default=True, nullable=False)
    has_heatmap = db.Column(db.Boolean, default=True, nullable=False)

    # Regional people counting configuration. A camera supports up to four
    # detection regions; the count controls which region cards are shown.
    region_count = db.Column(db.Integer, default=0, nullable=False)
    region_1_name = db.Column(db.String(80), nullable=True)
    region_2_name = db.Column(db.String(80), nullable=True)
    region_3_name = db.Column(db.String(80), nullable=True)
    region_4_name = db.Column(db.String(80), nullable=True)

    # Latest dwell time (seconds) and people count per region. A NULL dwell
    # means no lengthStay sample has arrived yet; 0 means the region is empty.
    region_1_dwell = db.Column(db.Integer, nullable=True)
    region_2_dwell = db.Column(db.Integer, nullable=True)
    region_3_dwell = db.Column(db.Integer, nullable=True)
    region_4_dwell = db.Column(db.Integer, nullable=True)
    region_1_people = db.Column(db.Integer, nullable=True)
    region_2_people = db.Column(db.Integer, nullable=True)
    region_3_people = db.Column(db.Integer, nullable=True)
    region_4_people = db.Column(db.Integer, nullable=True)

    # Latest counters reported by the camera. These are snapshots, not deltas.
    entry = db.Column(db.Integer, default=0)
    exit = db.Column(db.Integer, default=0)
    occupancy = db.Column(db.Integer, default=0)
    capacity = db.Column(db.Integer, default=0)

    def __init__(self, **kwargs):
        super(Camera, self).__init__(**kwargs)
        # Initialize regional fields if not set
        if self.region_count == 0:
            # Count non-null region names to determine region count
            region_names = [self.region_1_name, self.region_2_name, self.region_3_name, self.region_4_name]
            non_null_names = [name for name in region_names if name is not None]
            if non_null_names:
                self.region_count = len(non_null_names)
    last_seen = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    @classmethod
    def configured_capacity_total(cls):
        """Sum of user-configured maximum occupancies for enabled cameras."""
        return sum(
            int(camera.capacity or 0)
            for camera in cls.query.filter_by(enabled=True).all()
        )

    def is_online(self, timeout_seconds=None):
        if not self.enabled:
            return False

        timeout = timeout_seconds
        if timeout is None:
            timeout = current_app.config.get("OFFLINE_TIMEOUT_SECONDS", 300)
        if self.last_seen:
            if (datetime.utcnow() - self.last_seen).total_seconds() <= timeout:
                return True

        # Event-driven cameras can be idle for long periods. A ready
        # MediaMTX path proves the camera itself is still reachable.
        from services.mediamtx_service import mediamtx_service

        return mediamtx_service.is_path_ready(self.cam_id)

    def status_label(self, timeout_seconds=None):
        if not self.enabled:
            return "disabled"
        return "online" if self.is_online(timeout_seconds) else "offline"

    def region_names(self):
        return [
            getattr(self, f"region_{index}_name") or f"Region {index}"
            for index in range(1, 5)
        ]

    def to_dict(self):
        online = self.is_online()
        region_count = max(0, min(4, int(self.region_count or 0)))
        region_names = self.region_names()
        regions = [
            {
                "index": index,
                "name": region_names[index - 1],
                "dwell_seconds": getattr(self, f"region_{index}_dwell"),
                "people": getattr(self, f"region_{index}_people"),
            }
            for index in range(1, region_count + 1)
        ]
        return {
            "id": self.id,
            "cam_id": self.cam_id,
            "name": self.name,
            "asset_no": self.asset_no,
            "ip": self.ip,
            "device_sn": self.device_sn,
            "mac_address": self.mac_address,
            "rtsp_port": self.rtsp_port or 554,
            "enabled": bool(self.enabled),
            "online": online,
            "status": self.status_label(),
            "has_heatmap": bool(self.has_heatmap),
            "entry": self.entry or 0,
            "exit": self.exit or 0,
            "occupancy": self.occupancy or 0,
            "capacity": self.capacity or 0,
            "region_count": region_count,
            "region_names": region_names,
            "regions": regions,
            "last_seen": (
                self.last_seen.replace(tzinfo=timezone.utc).isoformat()
                if self.last_seen
                else None
            ),
            "last_updated": (
                self.last_seen.strftime("%d %b %Y %H:%M:%S") + " UTC"
                if self.last_seen
                else "Never"
            ),
            "stream_url": f"/webrtc/{self.cam_id}/",
            "webrtc_path": f"/{self.cam_id}",
            "heatmap_url": f"/api/v1/heatmap/{self.cam_id}/latest",
        }
