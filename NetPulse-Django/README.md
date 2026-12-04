# NetPulse Django

This is the independent Django version of the NetPulse network-monitoring exercise. It reuses the business scenario only: it does not connect to, import from, or change the FastAPI/React application or its SQLite database. Its local Django database is `NetPulse-Django/db.sqlite3`.

## Setup

Python 3.12 or newer is recommended.

### Linux/macOS

```bash
cd NetPulse-Django
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
```

### Windows PowerShell

```powershell
cd NetPulse-Django
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
```

Run `python manage.py createsuperuser` in a terminal and answer the prompts yourself to create an administrator. Do not put its password in source control, screenshots, or shared evidence. Start the server on the verified local development port:

```bash
python manage.py runserver 127.0.0.1:8085
```

Open the dashboard at <http://127.0.0.1:8085/> and the Django Admin at <http://127.0.0.1:8085/admin/>. Sign in with the superuser you created. Devices can be created, searched, filtered, changed, and deleted through standard Django Admin.

For local development, Django generates a temporary secret key at process start if `DJANGO_SECRET_KEY` is not set. To keep sessions stable across restarts, set `DJANGO_SECRET_KEY` in the shell or a private environment file; never commit a real key. `DJANGO_ALLOWED_HOSTS` can optionally override the local default host list.

## Django model and Admin

The `devices.Device` model has:

| Field | Django field | Behavior |
| --- | --- | --- |
| `device_id` | `CharField(max_length=20, unique=True)` | Unique network inventory ID |
| `device_name` | `CharField(max_length=100)` | Human-readable device name |
| `device_type` | `CharField` with choices | Router, Switch, or Server |
| `ip_address` | `GenericIPAddressField` | Validates IPv4 and IPv6 addresses |
| `status` | `CharField` with choices | Online by default; Online or Offline |
| `location` | `CharField(max_length=100)` | Device site |
| `created_at` | `DateTimeField(auto_now_add=True)` | Set once when the row is created |

`Device.__str__` returns the ID and name. The Admin list displays ID, name, type, IP, status, and location, with search on ID/name/IP and filters on type/status. Ordering is by device ID.

The project is `netpulse_django` (settings, root routes, and ASGI/WSGI entry points); `devices` is a Django app containing the reusable Device model, Admin registration, views, templates, and seed command. Django ORM queries are translated to SQLite SQL by Django's database backend.

## Server-rendered dashboard and MTV flow

Routes:

| URL | Purpose |
| --- | --- |
| `/` | Overview cards and recent devices |
| `/devices/` | Inventory table and GET search/type/status filters |
| `/admin/` | Django Admin CRUD |

The overview totals are computed from the current database, including the count of distinct locations. The inventory filters are server-side and read-only; search covers device name, ID, IP address, and location. Type and status filters can be combined. Invalid choice values are ignored, and the Clear link removes the query parameters. The Add Device links use Django URL reversing to reach the Admin add form.

Request flow (MTV): **browser → URL resolver → view → Device model/ORM → SQLite → Django template → browser**. The dashboard and inventory are ordinary HTML templates; there is no React, FastAPI, REST framework, or frontend build.

## Idempotent demo data

After applying migrations, add 15 sample devices:

```bash
python manage.py seed_devices
python manage.py seed_devices
```

On an otherwise empty database, the first run creates 15 devices: five of each type, spread across Chennai, Bengaluru, Hyderabad, Coimbatore, and Mumbai. Status counts are 11 Online and 4 Offline. The second run creates zero rows and reports the 15 existing rows. The command uses `get_or_create(device_id=..., defaults=...)`; an existing learner record is never overwritten or deleted. With learner-owned records already present, dashboard counts reflect the real database totals.

Explore the ORM in the Django shell:

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status="Online")
Device.objects.filter(device_type="Router")
Device.objects.filter(location="Chennai")
Device.objects.filter(device_name__icontains="router")
```

For example, `filter(status="Online")` becomes a SQL `WHERE` condition; `count()` is executed as a database count; and `device_name__icontains` becomes a case-insensitive partial match using the backend's SQL lookup.

## Validation and tests

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py test
```

Django's test runner uses an isolated temporary database. Coverage includes model defaults/uniqueness/string display, Admin registration and list access, empty/populated dashboard counts, inventory/search/type/status filtering, and seed repeatability/preservation.

## Evidence

Iteration 8 screenshots and command logs are saved in the parent workspace at `../Evidence/Iteration - 8/`. Never submit `.env`, passwords, or the local `db.sqlite3` file.

Screenshot checklist:

- Empty dashboard and inventory before seeding (0 devices and 0 locations).
- Django Admin Devices model with Add/Change links, populated changelist, a filter result, and the Add Device form.
- Populated dashboard and inventory after seeding.
- Inventory search by location/name, offline status filter, Router type filter, and combined type/status filter.
- First and second seed output, Django system/migration checks, and passing `python manage.py test`.
