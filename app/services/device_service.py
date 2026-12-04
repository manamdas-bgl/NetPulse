import builtins
from typing import Annotated
from uuid import UUID, uuid4

import structlog
from fastapi import Depends

from app import events
from app.device_ids import format_device_id, next_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummaryResponse,
    DeviceType,
)
from app.repositories.contracts import DeviceRepository
from app.repositories.dependencies import get_device_repository

logger = structlog.get_logger(__name__)
DEFAULT_PAGE_SIZE = 20


class DeviceAlreadyExistsError(Exception):
    def __init__(self, device_id: UUID) -> None:
        self.device_id = device_id
        super().__init__(f"Device {device_id} already exists")


class DeviceNotFoundError(Exception):
    def __init__(self, device_id: UUID) -> None:
        self.device_id = device_id
        super().__init__(device_id)


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceResponse) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        self._repository.add_device(device)
        logger.info(
            "device_registered", device_id=format_device_id(device.device_id)
        )
        return device.model_copy(deep=True)

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = sorted(
            self._repository.list_devices(), key=lambda device: device.device_id.int
        )
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [
                device for device in devices if device.device_type == device_type
            ]
        if search is not None and (query := search.strip().casefold()):
            devices = [
                device
                for device in devices
                if query
                in " ".join(
                    (
                        format_device_id(device.device_id),
                        device.name,
                        device.device_type,
                        str(device.ip_address),
                        device.status,
                    )
                ).casefold()
            ]

        page_size = limit
        if page_size is None and offset is not None:
            page_size = DEFAULT_PAGE_SIZE
        if page_size is None:
            return devices
        start = offset or 0
        return devices[start : start + page_size]

    def get_device_summary(self) -> DeviceSummaryResponse:
        devices = self._repository.list_devices()
        status_counts = {"online": 0, "offline": 0}
        device_types = set()

        for device in devices:
            status_counts[device.status] += 1
            device_types.add(device.device_type)

        return DeviceSummaryResponse(
            total_devices=len(devices),
            online_count=status_counts["online"],
            offline_count=status_counts["offline"],
            device_types=sorted(device_types),
        )

    def list_alerts(self) -> builtins.list[AlertResponse]:
        return self._repository.list_alerts()

    def get(self, device_id: UUID) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: UUID, status: DeviceStatus) -> DeviceResponse:
        device = self.get(device_id)
        updated_device = self._repository.update_status(device_id, status)
        if updated_device is None:
            raise DeviceNotFoundError(device_id)
        if device.status == "online" and updated_device.status == "offline":
            events.create_offline_alert(self._repository, device_id)
        if device.status != updated_device.status:
            logger.info(
                "device_status_changed",
                device_id=format_device_id(device_id),
                previous_status=device.status,
                new_status=updated_device.status,
            )
        return updated_device

    def create_device(self, payload: DeviceCreate) -> DeviceResponse:
        device = DeviceResponse(
            device_id=next_device_id(
                device.device_id for device in self._repository.list_devices()
            ),
            name=payload.name,
            device_type=payload.device_type,
            ip_address=payload.ip_address,
            status=payload.status,
        )
        return self.register(device)

    def get_device(self, device_id: UUID) -> DeviceResponse:
        return self.get(device_id)

    def delete_device(self, device_id: UUID) -> None:
        if not self._repository.delete_device(device_id):
            raise DeviceNotFoundError(device_id)


def get_device_service(
    repository: Annotated[DeviceRepository, Depends(get_device_repository)],
) -> DeviceService:
    return DeviceService(repository)