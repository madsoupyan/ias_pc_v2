from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    # Stored as a Werkzeug password hash. The column keeps its legacy name so
    # existing databases can be upgraded without a destructive rename.
    password_hash = db.Column("password", db.String(255), nullable=False)
    first_name = db.Column(db.String(80), default="—")
    last_name = db.Column(db.String(80), default="—")
    email = db.Column(db.String(120), default="—")
    role = db.Column(db.String(50), default="USER", nullable=False)
    auth_mode = db.Column(db.String(50), default="Local account")
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        try:
            return check_password_hash(self.password_hash, password)
        except (ValueError, TypeError):
            # Never accept a malformed/legacy plaintext value. The seed routine
            # hashes legacy passwords at startup before authentication is used.
            return False

    @property
    def is_admin(self):
        return self.role == "ADMINISTRATOR"

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "first_name": self.first_name or "—",
            "last_name": self.last_name or "—",
            "email": self.email or "—",
            "role": self.role,
            "auth_mode": self.auth_mode or "Local account",
            "active": bool(self.active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }
