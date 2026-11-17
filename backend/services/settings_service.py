from extensions import db
from models import Setting

DEFAULTS = {
    "site_name": "Integrated Automation System",
    "occupancy_threshold": 80,
    "refresh_interval_seconds": 15,
    "timezone": "UTC",
}

INT_FIELDS = {
    "occupancy_threshold": (1, 100),
    "refresh_interval_seconds": (5, 300),
}


def _coerce(key, value):
    if key in INT_FIELDS:
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be a number")
        minimum, maximum = INT_FIELDS[key]
        if number < minimum or number > maximum:
            raise ValueError(f"{key} must be between {minimum} and {maximum}")
        return number

    if key == "site_name":
        text = str(value or "").strip()
        if not text or len(text) > 120:
            raise ValueError("site_name must be 1-120 characters")
        return text

    if key == "timezone":
        text = str(value or "").strip()
        if not text or len(text) > 64:
            raise ValueError("timezone must be 1-64 characters")
        return text

    raise ValueError(f"Unknown setting: {key}")


def ensure_defaults():
    changed = False
    for key, value in DEFAULTS.items():
        if db.session.get(Setting, key) is None:
            db.session.add(Setting(key=key, value=str(value)))
            changed = True
    if changed:
        db.session.commit()


def get_all():
    values = dict(DEFAULTS)
    for row in Setting.query.all():
        if row.key in DEFAULTS:
            try:
                values[row.key] = _coerce(row.key, row.value)
            except ValueError:
                values[row.key] = DEFAULTS[row.key]
    return values


def get_value(key, default=None):
    row = db.session.get(Setting, key)
    if row is None:
        return DEFAULTS.get(key, default)
    try:
        return _coerce(key, row.value)
    except ValueError:
        return DEFAULTS.get(key, default)


def get_int(key, default=0):
    value = get_value(key, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def set_many(data):
    if not isinstance(data, dict):
        raise ValueError("Settings payload must be an object")

    unknown = [key for key in data if key not in DEFAULTS]
    if unknown:
        raise ValueError("Unknown settings: " + ", ".join(sorted(unknown)))

    for key, raw_value in data.items():
        value = _coerce(key, raw_value)
        row = db.session.get(Setting, key)
        if row is None:
            db.session.add(Setting(key=key, value=str(value)))
        else:
            row.value = str(value)

    db.session.commit()
    return get_all()
