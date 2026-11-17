from datetime import datetime

from extensions import db


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    camera_id = db.Column(db.Integer, nullable=True, index=True)
    cam_id = db.Column(db.String(50), nullable=False, index=True)
    event_type = db.Column(db.String(20), nullable=False)  # entry / exit
    count = db.Column(db.Integer, default=0)
    message = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime, default=datetime.utcnow, nullable=False, index=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "camera_id": self.camera_id,
            "cam_id": self.cam_id,
            "type": self.event_type,
            "count": self.count or 0,
            "message": self.message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "time": (
                self.created_at.strftime("%H:%M:%S") if self.created_at else "--:--:--"
            ),
        }
