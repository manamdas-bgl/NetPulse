# NetPulse

NetPulse is a modular FastAPI application for registering devices, tracking their online status, and listing offline alerts. It uses a SQLite repository that implements the `DeviceRepository` protocol.

## Run

Install the requirements and start the development server from the project root:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The API is served at `http://127.0.0.1:8000`. Interactive Swagger documentation is available at `/docs`, with the generated OpenAPI document at `/openapi.json`.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports async endpoints such as the simulated probe, unlike the older synchronous WSGI interface. In this small lab, the async probe performs a synchronous SQLAlchemy lookup, which can block the event loop; production code should offload the lookup or use an async database driver.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/devices` | Register a device. Device types are `router`, `switch`, or `server`; `ip_address` must be IPv4; status defaults to `online`. |
| `GET` | `/devices` | List devices with optional `status`, `device_type`, `search`, `limit`, and `offset` query parameters. |
| `GET` | `/devices/{device_id}` | Retrieve a device. |
| `PATCH` | `/devices/{device_id}/status` | Set status to `online` or `offline`. |
| `GET` | `/devices/summary` | Return device totals, status counts, and sorted unique device types. |
| `GET` | `/devices/{device_id}/probe` | Run a deterministic simulated probe; it does not contact a real device or change saved status. |
| `GET` | `/alerts` | List saved alerts. |
| `GET` | `/analytics/devices` | Return device-type/status aggregates, per-device alert counts, repeated-alert devices, and each device's latest alert. |
| `GET` | `/health` | Return `{"status":"ok"}`. |

An offline alert is created only when an existing device changes from `online` to `offline`. Registering a device as offline or setting an already-offline device offline again does not create another alert.

New device IDs are assigned sequentially starting at `RTR-201`. Existing UUID device IDs are migrated to this format on startup. Device and alert data are stored in `netpulse.db` and persist across application restarts. The database is created on startup.

`GET /devices` returns all matching devices when neither `limit` nor `offset` is provided. Supplying an `offset` without a `limit` uses the default page size of 20. The maximum `limit` is 100; limits must be positive and offsets non-negative. Results are ordered by device ID before pagination. `search` performs a case-insensitive partial match against the device ID, name, type, IP address, and status.

## Seed demo devices

From the project root, run the seed script twice to confirm repeatability:

```bash
python scripts/seed_devices.py
python scripts/seed_devices.py
```

The script adds the 15 demo devices used by the Iteration-5 exercise and prints inserted and skipped counts. It skips records with an existing matching name or IP address, does not overwrite existing devices, and preserves their statuses.

## Advanced SQLite analytics

`GET /analytics/devices` is a read-only SQLAlchemy analytics endpoint built on the existing `devices` and `alerts` tables. `devices` contains `device_id`, `name`, `device_type`, `ip_address`, and `status`; `alerts` contains `id`, `device_id`, `message`, and `timestamp`. The current schema has no declared foreign-key constraint or ORM relationship between these tables, so analytics associates rows through the shared `device_id` value without changing existing records.

The response includes total/online/offline device counts, online/offline counts by device type, total alerts, alert counts for every device (including zero-alert devices), repeated-alert devices, and the latest alert for each device that has alerts. SQLAlchemy queries use boolean predicates, `COUNT`, `GROUP BY`, an inner join, a left outer join, `HAVING`, `ORDER BY`, and a correlated latest-alert subquery. Empty databases return zero counts and empty alert lists.

The query plan showed SQLite creating an automatic index for the alert-count left join and scanning `alerts` for the correlated latest-alert lookup. The composite `alerts(device_id, timestamp, id)` index is therefore created idempotently at application startup: it supports per-device joins/counts and the correlated lookup ordered by timestamp and ID. `id` breaks timestamp ties consistently.

## Iteration 7 demo alerts

The demo seed requires the existing `RTR-202`, `RTR-205`, and `RTR-208` devices; it creates four clearly marked alert rows, with two alerts for `RTR-202`. Back up `netpulse.db` before the first run. The submitted pre-seed snapshot is `Evidence/Iteration - 7/netpulse-before-demo-alerts.db`.

```bash
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py
python scripts/seed_demo_alerts.py --cleanup
```

The second run skips existing marked records instead of duplicating them. Cleanup removes only alerts whose messages start with `DEMO | Iteration 7 |`; all other alert and device records are left unchanged. To restore the exact pre-seed database instead, stop the API and restore the saved SQLite backup.

Structured logs apply a last-resort redaction to exact top-level fields named `password`, `token`, `api_key`, `authorization`, or `secret`, regardless of case. Developers must still avoid logging complete request bodies, personal data, or nested sensitive structures; the redactor does not recursively inspect nested values.

## Logging and Request IDs

Application events are emitted as one JSON object per line. For example, an online-to-offline transition can produce:

```json
{"event":"device_status_changed","level":"info","request_id":"lab-trace-401","device_id":"RTR-204","previous_status":"online","new_status":"offline","timestamp":"2026-12-01T04:54:05.064954Z"}
{"event":"offline_alert_created","level":"info","request_id":"lab-trace-401","device_id":"RTR-204","timestamp":"2026-12-01T04:54:05.064556Z"}
{"event":"request_completed","level":"info","request_id":"lab-trace-401","method":"PATCH","path":"/devices/{device_id}/status","status_code":200,"duration_ms":18.06,"timestamp":"2026-12-01T04:54:05.079096Z"}
```

`request_id` correlates log events for one HTTP request. A valid `X-Request-ID` is echoed in the response; a missing or invalid value is replaced with a generated ID. `device_id` identifies a stored device and remains the same across requests. One request may refer to a device, while a device may appear in many requests.

`INFO` records normal workflow events and request completion. `WARNING` records handled domain errors such as a missing or duplicate device. `ERROR` records unexpected request failures with a sanitized stack trace before the exception is re-raised. Do not log full request bodies, personal data, credentials, tokens, connection URLs, or nested sensitive structures. Redaction is a last-resort mask for exact top-level sensitive field names, not permission to log unsafe data.

The API uses FastAPI on ASGI, but its SQLAlchemy session and repository operations are synchronous. A synchronous database lookup can block the event loop while it runs; for this lab that keeps persistence simple, while higher-throughput async applications should offload blocking work or use an async database driver.

## Development

Run the test suite from the project root:

```bash
pytest -q
```

Run the sequential-versus-concurrent async probe demo:

```bash
python -m examples.async_probe_demo
```

## Iteration 9 secure authentication

Copy `.env.example` to `.env`, set local demo passwords, and start the API:

```bash
cp .env.example .env
# Replace local placeholder values in .env; never commit it.
python -m scripts.seed_users
python -m scripts.seed_users
python -m uvicorn app.main:app --reload --port 8001
```

The seed creates `netpulse-admin` and `netpulse-viewer` only when missing. The second run skips both
existing accounts and does not overwrite passwords or roles. Passwords and JWT secrets are never
returned by the API or printed by seed scripts.

| Method | Path | Access |
| --- | --- | --- |
| `POST` | `/auth/login` | Public |
| `GET` | `/auth/me` | Authenticated |
| `GET` | `/health`, `/docs`, `/openapi.json` | Public |
| `GET` | `/devices`, `/alerts`, `/analytics/devices` | Authenticated |
| `POST` | `/devices`, `PATCH /devices/{device_id}/status` | Admin |

JWTs are kept in memory by React and refresh requires login again. Viewer users can see the dashboard
but cannot see or use write controls. The backend remains the authorization boundary and returns 403
if a viewer sends a write request directly.

## React dashboard

The TypeScript React dashboard in `frontend/` fetches `GET /devices` through the Vite development proxy at `http://127.0.0.1:8000`. Start FastAPI in one terminal, then use a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). The dashboard displays device status metrics and an inventory table. The Add Device form submits the name, device type, and IPv4 address to `POST /devices`; inventory search, status, and device-type filters are sent to `GET /devices`. The Device Analytics distribution and Alert Analytics panels use the live `GET /analytics/devices` response and refresh after registration. Pagination controls and device status editing are not included.
