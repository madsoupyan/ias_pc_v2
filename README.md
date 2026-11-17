# IAS PC — People Counting & Retail Traffic Analytics

IAS PC turns Milesight people-counting events into a small operations dashboard:
entry/exit counts, current occupancy, traffic, trends, camera status, live WebRTC
video, heatmaps, users, reports, and system settings.

The stack is designed to run on a trusted store LAN and is deployed with Docker
Compose.

## Architecture

```text
Milesight camera
  ├─ HTTP POST /milesight ───────────────► Flask backend ──► InfluxDB 2.7
  │                                           │                (people_counting)
  │                                           ├─► SQLite / PostgreSQL
  │                                           │   (users, cameras, events, settings)
  │                                           └─► Redis (rate limits)
  ├─ RTSP ───────────────────────────────► MediaMTX ──► WebRTC /webrtc/<cam_id>/
  └─ FTP ────────────────────────────────► vsftpd volume ──► heatmap endpoint

Browser ──► nginx :80 (Vue SPA + /api + /milesight + /health + /webrtc proxy)
```

| Service | Container | Host port | Purpose |
| --- | --- | --- | --- |
| Frontend / nginx | `ias_frontend` | `80` | Vue SPA, API/ingest/WebRTC reverse proxy |
| Backend | `ias_backend` | `127.0.0.1:5000` | Flask API, ingest, analytics, auth |
| InfluxDB | `ias_influxdb` | `127.0.0.1:8086` | Time-series counters |
| MediaMTX | `ias_mediamtx` | `1935`, `8554`, `8888`, `8889`, `8189/udp` | RTSP → WebRTC/HLS |
| FTP | `ftp_server` | `21`, `21000-21010` | Heatmap uploads |
| Redis | `ias_redis` | internal | Rate limiting |

The backend also has a short-lived `ias_backend_init` container that runs database
bootstrap/migrations before the API starts.

## Quick start

### Prerequisites

- Docker Engine + Docker Compose v2
- A Milesight camera reachable from the Docker host
- The host LAN IP for WebRTC ICE candidates

### Configuration

The live secrets file is the repository-root `.env`, symlinked as
`ias_pc/.env`:

```text
Redone people counting v2/
├── .env                 # real secrets, mode 600, never commit
├── .env.example         # template
└── ias_pc/
    ├── docker-compose.yml
    ├── .env -> ../.env
    └── ...
```

For a fresh checkout:

```bash
cd ias_pc
cp ../.env.example ../.env
ln -sfn ../.env .env
chmod 600 ../.env
$EDITOR ../.env
```

At minimum set:

- `SECRET_KEY`, `JWT_SECRET_KEY`
- `INGEST_TOKEN`
- `ADMIN_PASSWORD` (initial bootstrap only)
- `INFLUXDB_INIT_ADMIN_TOKEN`
- `MEDIAMTX_API_PASSWORD`
- `MEDIAMTX_RTSP_PASSWORD`
- `FTP_PASS`
- `CORS_ORIGINS` if the dashboard is not served from the same origin
- `INGEST_ALLOWED_IPS` if the camera cannot send a token header

### Start

```bash
cd ias_pc
docker compose up -d --build
docker compose ps
curl http://127.0.0.1/health
```

The dashboard is at `http://<host-lan-ip>/`. The backend binds to localhost only;
nginx is the public entry point.

### Data volumes

The three production data volumes are marked `external: true` in
`docker-compose.yml` so `docker compose down -v` cannot delete them:

```text
redonepeoplecountingv2_influxdb-data
redonepeoplecountingv2_backend-data
redonepeoplecountingv2_ftp-data
```

On a brand-new machine, create them first:

```bash
docker volume create redonepeoplecountingv2_influxdb-data
docker volume create redonepeoplecountingv2_backend-data
docker volume create redonepeoplecountingv2_ftp-data
```

Or remove `external: true` from the three entries in `docker-compose.yml` for a
throwaway test deployment.

### First login

Use the `ADMIN_USERNAME` / `ADMIN_PASSWORD` from `.env`, then immediately change
the password from **Users**. The password in `.env` is only used to bootstrap an
empty database; it is not a permanent credential store.

## Camera integration

### Create the camera

In **Cameras → Add camera**, set:

- `cam_id` — MediaMTX path and URL key, e.g. `cam1`
- `name` — display name
- `ip`, `rtsp_port`
- `device_sn` — preferred stable identity
- `mac_address` — fallback identity
- `max occupancy capacity` — optional; used for the occupancy percentage alert
- `has_heatmap` / `enabled`

Incoming events bind to a camera by serial number first, then MAC address, then
`cam_id`/name/IP. The serial number is the most reliable choice.

### Milesight HTTP notification

Point the camera's people-counting HTTP notification at:

```text
http://<host-lan-ip>/milesight
```

Use `POST`, `Content-Type: application/json`. Send the ingest token in a header:

```http
X-Ingest-Token: <INGEST_TOKEN>
```

A query-string token is also supported:

```text
http://<host-lan-ip>/milesight?token=<INGEST_TOKEN>
```

Example payload:

```json
{
  "device": "Network Camera",
  "sn": "40562611CJ798909",
  "mac": "1c:c3:16:55:c0:e2",
  "line": 0,
  "human_in": 1207,
  "human_out": 1088,
  "human_capacity": 119,
  "human_sum": 2295,
  "timestamp": "2026-11-05 10:20:49"
}
```

The endpoint also accepts `/api/v1/ingest/milesight` through nginx.

If the camera cannot send custom headers, use the source-IP allowlist:

```dotenv
REQUIRE_INGEST_TOKEN=true
INGEST_ALLOWED_IPS=192.168.0.105
```

Allowlisted cameras may post without a token. A token that is present but invalid
is still rejected. Keep the allowlist limited to camera addresses.

### Field semantics

Milesight reports cumulative counters:

| Field | Meaning | Used for |
| --- | --- | --- |
| `human_in` | cumulative entries | Entry delta over the selected range |
| `human_out` | cumulative exits | Exit delta over the selected range |
| `human_capacity` | people currently inside | Occupancy snapshot |
| `human_sum` | total in + out traffic | Traffic snapshot |

The dashboard's **Entry** and **Exit** are deltas inside the selected range.
**Occupancy** is the latest `human_capacity` at or before the end of the range
(with a 30-day idle fallback); the card also shows peak and average occupancy
inside the range. **Traffic** is the latest `human_sum` at range end. The
**Increase rate** compares the selected range's entries with the immediately
preceding equal-length range. The trend graph uses complete time buckets across
the range, including zero buckets.

Milesight may send the same camera-wide counters once per detection line. The
analytics layer groups by camera identity and field, and collapses duplicate
line notifications at the same timestamp. It deliberately does not sum detection
lines, which would double-count traffic.

### Timestamps

Milesight commonly sends local wall-clock timestamps without an offset. Set the
camera timezone explicitly:

```dotenv
INGEST_TIMEZONE=Asia/Shanghai
```

- Naive timestamps are interpreted in `INGEST_TIMEZONE`.
- ISO timestamps with an offset are respected.
- Unix timestamps (seconds or milliseconds) are treated as UTC.

If the camera clock or OSD date is wrong, fix it in the camera UI/NTP settings.
The ingest pipeline can only correct the timezone assumption; it cannot fix a
wrong camera clock.

### Counter resets

A decreasing camera counter is treated as a reset. The new value becomes the
baseline for the next delta. If you reset both the camera counters and the
dashboard data, use the reset procedure below so the first post after the reset
is treated as a baseline instead of a large event.

## Live video (MediaMTX / WebRTC)

The backend creates/updates MediaMTX paths from enabled cameras on startup
(`SYNC_MEDIAMTX_ON_START=true`) and whenever a camera is added or edited.

The live player is same-origin:

```text
http://<host-lan-ip>/webrtc/<cam_id>/
```

nginx proxies `/webrtc/` to MediaMTX port `8889`. The `proxy_redirect` rules in
`frontend/nginx.conf` rewrite MediaMTX WHEP session URLs from `/cam1/whep/...` to
`/webrtc/cam1/whep/...`. Do not remove those rules; without them the browser's
PATCH/DELETE requests hit the SPA and playback fails with `405`.

### Stream selection

`MEDIAMTX_RTSP_PATH` controls which camera stream MediaMTX pulls:

```dotenv
# Stable 704x576 H.264, recommended for the dashboard
MEDIAMTX_RTSP_PATH=sub

# Full 4K stream; can drop RTP packets on a busy network
# MEDIAMTX_RTSP_PATH=main
```

The live view does not affect people-counting data or heatmaps.

### WebRTC network requirements

- `webrtcAdditionalHosts` in `mediamtx.yml` must contain the host LAN IP
  (currently `192.168.0.193`). Update it if the server IP changes.
- Browsers must reach UDP `8189` on the Docker host.
- Ports `8889` (WHEP/HTTP) and `8189/udp` must be allowed on the LAN.
- The stream is currently read-only and open to the trusted LAN. Restrict these
  ports at the firewall for stricter deployments.

### Live-view troubleshooting

```bash
docker logs --tail 100 ias_mediamtx
docker logs --tail 100 ias_backend
```

A healthy WHEP session returns:

```text
OPTIONS /webrtc/<cam_id>/whep  → 204
POST    /webrtc/<cam_id>/whep  → 201
PATCH   /webrtc/<cam_id>/whep/<session> → 204
```

If the player shows a spinner:

- Check the MediaMTX path is `ready`:
  ```bash
  curl -u "$MEDIAMTX_API_USERNAME:$MEDIAMTX_API_PASSWORD" \
    http://127.0.0.1:9997/v3/paths/get/cam1
  ```
- Check for RTP packet-loss messages in `ias_mediamtx`.
- Switch `MEDIAMTX_RTSP_PATH` from `main` to `sub` for a lighter stream.
- Confirm UDP `8189` is reachable from the browser machine.

## Heatmaps (FTP)

The camera uploads heatmap images to the FTP server. The backend reads them from
the shared volume at `/app/ftp_data`.

- FTP host: Docker host LAN IP
- FTP port: `21` (passive range `21000-21010`)
- FTP user/password: `FTP_USER` / `FTP_PASS`
- Upload directory: `/cam1/` (the camera `cam_id`), or a folder named after the
  camera serial/MAC
- Filename: any `.jpg`, `.jpeg`, or `.png` (for example `space_2026-11-05.jpg`)

The backend endpoint is authenticated:

```text
GET /api/v1/heatmap/<cam_id>/latest
```

It serves the newest file by modification time. The camera must have
`has_heatmap` enabled.

### Permissions

The FTP container writes with `FILE_OPEN_MODE=0666` and `LOCAL_UMASK=022`; the
backend runs as uid `10001`. If the endpoint returns 404/403 for files that exist:

```bash
docker exec -u root ias_backend chmod -R a+rX /app/ftp_data
```

## Analytics and reports

InfluxDB settings:

```text
org:    camart
bucket: people_count
measurement: people_counting
```

Changing the dashboard range re-queries analytics and updates Entry, Exit,
Occupancy (end value plus peak/average), Increase rate, and the trend graph.
Camera online counts and service health remain current-state indicators rather
than historical range data.

The API supports these ranges:

```text
5min, 30min, 1h, 6h, 12h, 24h, 1d, 2d, 5d, 7d, 1w,
30d, 1m, 90d, 6m, 1y, 365d, custom
```

Reports are generated from the same Influx data and map devices back to cameras
by serial number or MAC. The CSV contains per-camera entry/exit/occupancy plus
total in/out, occupancy, traffic, and increase rate.

The occupancy percentage alert is only calculated when a camera has a
`max occupancy capacity` greater than zero. Set it in the camera edit form.

## Reset and maintenance

### Reset one camera's dashboard history

This resets the SQLite counters/events and removes that camera's Influx points.
The camera itself is not modified. The next camera post becomes the baseline.

```bash
docker exec -i ias_backend python - <<'PY'
from datetime import datetime, timedelta, timezone
from app_factory import create_app
from extensions import db
from models import Camera, Event
from services.influx_service import influx_service

CAM_ID = "cam1"
DEVICE_SN = "40562611CJ798909"  # set to "" if unknown

app = create_app()
with app.app_context():
    camera = Camera.query.filter_by(cam_id=CAM_ID).first()
    if camera:
        camera.entry = 0
        camera.exit = 0
        camera.occupancy = 0
        camera.last_seen = None
        db.session.commit()

    Event.query.filter_by(cam_id=CAM_ID).delete(synchronize_session=False)
    db.session.commit()

    predicate = '_measurement="people_counting"'
    if DEVICE_SN:
        predicate += f' AND ("sn"="{DEVICE_SN}" OR "cam_id"="{CAM_ID}")'
    else:
        predicate += f' AND "cam_id"="{CAM_ID}"'

    influx_service.client.delete_api().delete(
        datetime(1970, 1, 1, tzinfo=timezone.utc),
        datetime.now(timezone.utc) + timedelta(days=1),
        predicate,
        bucket=influx_service.bucket,
        org=influx_service.org,
    )
    print("reset complete")
PY
```

After this, the dashboard shows zero for the selected range until new crossings
arrive. The camera page may briefly show `offline` until the next ingest.

### Reset only events

```bash
docker exec -i ias_backend python - <<'PY'
from app_factory import create_app
from extensions import db
from models import Event

app = create_app()
with app.app_context():
    Event.query.delete(synchronize_session=False)
    db.session.commit()
    print("events cleared")
PY
```

### Reset all analytics data

Only do this when you intentionally want a clean Influx bucket:

```bash
docker exec -i ias_backend python - <<'PY'
from datetime import datetime, timedelta, timezone
from app_factory import create_app
from services.influx_service import influx_service

app = create_app()
with app.app_context():
    influx_service.client.delete_api().delete(
        datetime(1970, 1, 1, tzinfo=timezone.utc),
        datetime.now(timezone.utc) + timedelta(days=1),
        '_measurement="people_counting"',
        bucket=influx_service.bucket,
        org=influx_service.org,
    )
    print("all people_counting data cleared")
PY
```

### Camera-side counter reset

Use the Milesight web UI to reset its people-counting counters. The backend
detects the decrease and starts a new baseline. If you also want the dashboard
history cleared, run the one-camera reset above.

### Volumes and `down -v`

`docker compose down` stops the stack but preserves the external data volumes.
`docker compose down -v` removes Compose-managed volumes; the three external data
volumes are protected by `external: true`, but the Redis volume is not. Avoid
`down -v` unless you intend a full cleanup.

Back up before risky maintenance:

```bash
# SQLite database from the backend volume
docker run --rm -v redonepeoplecountingv2_backend-data:/data -v "$PWD":/backup \
  alpine tar czf /backup/backend-data.tgz -C /data .

# InfluxDB volume (stop Influx first for a consistent copy)
docker run --rm -v redonepeoplecountingv2_influxdb-data:/data -v "$PWD":/backup \
  alpine tar czf /backup/influxdb-data.tgz -C /data .
```

## Security checklist

- Change the admin password from **Users**; the bootstrap password is weak.
- Rotate `SECRET_KEY`, `JWT_SECRET_KEY`, `INGEST_TOKEN`, `MEDIAMTX_API_PASSWORD`,
  `MEDIAMTX_RTSP_PASSWORD`, and `FTP_PASS`.
- The InfluxDB token is still the legacy value in `.env`. Create a new token in
  the InfluxDB UI, update `INFLUXDB_INIT_ADMIN_TOKEN` / backend `INFLUX_TOKEN`,
  restart the backend, then revoke the old token.
- If you change `MEDIAMTX_API_PASSWORD`, update the `api` user password in
  `mediamtx.yml` as well.
- Put HTTPS in front of nginx (Caddy, Traefik, or a TLS nginx) before exposing
  the dashboard outside the trusted LAN. Set `CORS_ORIGINS` to the HTTPS origin.
- Keep the backend, InfluxDB, MediaMTX API, and FTP ports firewalled from the
  internet. Only the dashboard port should be reachable by users.
- Keep `REQUIRE_INGEST_TOKEN=true` and limit `INGEST_ALLOWED_IPS` to camera IPs.
- Keep `.env` mode `600` and never commit it.
- MediaMTX streams are currently read-only public on the LAN. Add stream auth or
  restrict access if the LAN is not trusted.

## Troubleshooting

### Camera posts return 401

- Confirm the camera sends `X-Ingest-Token` or `?token=...`.
- If the camera cannot send headers, add its source IP to `INGEST_ALLOWED_IPS`.
- Check the request reached nginx:

```bash
docker logs --tail 50 ias_frontend | grep milesight
```

### Camera posts return 202 but analytics is empty

- Confirm the camera timestamps are not in the future. Set `INGEST_TIMEZONE`
  correctly and check Influx points.
- Confirm the camera's serial/MAC matches the camera record.
- Check the camera is sending all four fields (`human_in`, `human_out`,
  `human_capacity`, `human_sum`).
- Query Influx directly:

```bash
docker exec -i ias_backend python - <<'PY'
from services.influx_service import influx_service
q = '''
from(bucket: "people_count")
  |> range(start: -1h)
  |> filter(fn: (r) => r["_measurement"] == "people_counting")
  |> keep(columns: ["_time","_value","_field","sn","cam_id","line_number"])
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 20)
'''
for table in influx_service.query_api.query(org=influx_service.org, query=q):
    for record in table.records:
        print(record.values)
PY
```

### Report shows an unmapped device

The report maps Influx `sn` or `mac_address` to the camera record. Add the
camera's serial/MAC in **Cameras → Edit**. Old records without those tags cannot
be mapped automatically.

### Live view stays on a spinner

- Check `docker logs --tail 100 ias_mediamtx` for packet loss.
- Switch to `MEDIAMTX_RTSP_PATH=sub`.
- Confirm the MediaMTX path is `ready`.
- Confirm `webrtcAdditionalHosts` matches the host LAN IP and UDP `8189` is open.
- Confirm the nginx `proxy_redirect` rules are present.
- In the browser devtools, WHEP should show `POST 201` and `PATCH 204`.

### Heatmap missing

- Confirm the camera uploaded files to `/cam1/` (or its SN/MAC folder) on the FTP
  volume.
- Check permissions with the `chmod` command above.
- Confirm `has_heatmap` is enabled for the camera.

### `docker compose` volume warning

If Compose warns that the preserved volumes were created for another project,
the `external: true` entries in `docker-compose.yml` are the intended fix. If
the warning returns, check that the three volume names still match:

```bash
docker volume ls | grep redonepeoplecountingv2
```

## Tests

Backend:

```bash
docker run --rm --user root \
  -v "$PWD/backend:/app" -w /app \
  --entrypoint sh ias-backend:dev \
  -c "pip install --quiet pytest==8.2.2 && pytest -q"
```

Frontend:

```bash
cd frontend
npm ci
npm run build
npm audit
```

## Current lab deployment notes

These values are environment-specific; update them when the host or camera
changes.

- Dashboard: `http://192.168.0.193/`
- Camera: `192.168.0.105`, `cam1`, SN `40562611CJ798909`,
  MAC `1c:c3:16:55:c0:e2`
- MediaMTX live source: `sub` (704×576 H.264); `main` is 4K and less stable
- MediaMTX WebRTC additional host: `192.168.0.193`
- InfluxDB: org `camart`, bucket `people_count`
- Data volumes: `redonepeoplecountingv2_{influxdb,backend,ftp}-data`
- Camera max occupancy capacity is `0` by default; set it in the camera edit form
  to enable the occupancy percentage alert.
