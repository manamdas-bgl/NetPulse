from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app.db.models
from app.db import database
from app.db.database import Base
from app.db.migrations import migrate_legacy_device_ids
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService

DEMO_DEVICES = (
    DeviceCreate(
        name="Cisco-Core-Router-01",
        device_type="router",
        ip_address="192.168.60.11",
        status="online",
    ),
    DeviceCreate(
        name="Branch-Router-02",
        device_type="router",
        ip_address="192.168.60.12",
        status="offline",
    ),
    DeviceCreate(
        name="Office-Router-03",
        device_type="router",
        ip_address="192.168.60.13",
        status="online",
    ),
    DeviceCreate(
        name="Edge-Router-04",
        device_type="router",
        ip_address="192.168.60.14",
        status="online",
    ),
    DeviceCreate(
        name="Lab-Router-05",
        device_type="router",
        ip_address="192.168.60.15",
        status="offline",
    ),
    DeviceCreate(
        name="Cisco-Edge-Switch-01",
        device_type="switch",
        ip_address="10.20.60.21",
        status="online",
    ),
    DeviceCreate(
        name="Floor-Switch-02",
        device_type="switch",
        ip_address="10.20.60.22",
        status="online",
    ),
    DeviceCreate(
        name="Branch-Switch-03",
        device_type="switch",
        ip_address="10.20.60.23",
        status="offline",
    ),
    DeviceCreate(
        name="Lab-Switch-04",
        device_type="switch",
        ip_address="10.20.60.24",
        status="online",
    ),
    DeviceCreate(
        name="Access-Switch-05",
        device_type="switch",
        ip_address="10.20.60.25",
        status="online",
    ),
    DeviceCreate(
        name="App-Server-01",
        device_type="server",
        ip_address="172.16.60.31",
        status="online",
    ),
    DeviceCreate(
        name="Database-Server-02",
        device_type="server",
        ip_address="172.16.60.32",
        status="online",
    ),
    DeviceCreate(
        name="Backup-Server-03",
        device_type="server",
        ip_address="172.16.60.33",
        status="offline",
    ),
    DeviceCreate(
        name="File-Server-04",
        device_type="server",
        ip_address="172.16.60.34",
        status="online",
    ),
    DeviceCreate(
        name="Monitoring-Server-05",
        device_type="server",
        ip_address="172.16.60.35",
        status="online",
    ),
)


def seed_devices() -> tuple[int, int]:
    Base.metadata.create_all(bind=database.engine)
    migrate_legacy_device_ids(database.engine)

    inserted = 0
    skipped = 0
    with database.SessionLocal.begin() as session:
        repository = SQLAlchemyDeviceRepository(session)
        service = DeviceService(repository)
        existing_devices = repository.list_devices()
        existing_names = {device.name.casefold() for device in existing_devices}
        existing_addresses = {str(device.ip_address) for device in existing_devices}

        for demo_device in DEMO_DEVICES:
            name_key = demo_device.name.casefold()
            address_key = str(demo_device.ip_address)
            if name_key in existing_names or address_key in existing_addresses:
                skipped += 1
                continue

            service.create_device(demo_device)
            existing_names.add(name_key)
            existing_addresses.add(address_key)
            inserted += 1

    return inserted, skipped


def main() -> None:
    inserted, skipped = seed_devices()
    print(f"Inserted {inserted} devices; skipped {skipped} existing devices.")


if __name__ == "__main__":
    main()
