from sqlalchemy.engine import Engine

from app.db import database
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService
from scripts.seed_devices import seed_devices


def test_seed_is_idempotent_and_preserves_existing_device(
    database_engine: Engine,
) -> None:
    with database.SessionLocal.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        existing = service.create_device(
            DeviceCreate(
                name="existing-device",
                device_type="router",
                ip_address="192.0.2.200",
            )
        )

    assert seed_devices() == (15, 0)
    assert seed_devices() == (0, 15)

    with database.SessionLocal() as session:
        repository = SQLAlchemyDeviceRepository(session)
        devices = repository.list_devices()
        preserved = repository.get_device(existing.device_id)

    assert len(devices) == 16
    assert preserved == existing
    assert sum(device.status == "online" for device in devices) == 12
    assert sum(device.status == "offline" for device in devices) == 4
