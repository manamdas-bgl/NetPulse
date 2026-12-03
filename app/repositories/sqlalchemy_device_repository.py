from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceResponse, DeviceStatus, StatusUpdate


class SQLAlchemyDeviceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @staticmethod
    def _device_response(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=row.status,
        )

    def _get_device_row(self, device_id: UUID) -> DeviceRow | None:
        return self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )

    def add_device(self, device: DeviceResponse) -> None:
        self._session.add(
            DeviceRow(
                device_id=device.device_id,
                name=device.name,
                device_type=device.device_type,
                ip_address=str(device.ip_address),
                status=device.status,
            )
        )

    def list_devices(self) -> list[DeviceResponse]:
        rows = self._session.scalars(select(DeviceRow)).all()
        return [self._device_response(row) for row in rows]

    def get_device(self, device_id: UUID) -> DeviceResponse | None:
        row = self._get_device_row(device_id)
        return self._device_response(row) if row is not None else None

    def update_status(
        self, device_id: UUID, status: DeviceStatus
    ) -> DeviceResponse | None:
        row = self._get_device_row(device_id)
        if row is None:
            return None
        row.status = StatusUpdate(status=status).status
        return self._device_response(row)

    def save_alert(self, alert: AlertResponse) -> None:
        self._session.add(
            AlertRow(
                device_id=alert.device_id,
                message=alert.message,
                timestamp=alert.timestamp,
            )
        )

    def list_alerts(self) -> list[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
        return [
            AlertResponse(
                device_id=row.device_id,
                message=row.message,
                timestamp=row.timestamp,
            )
            for row in rows
        ]

    def delete_device(self, device_id: UUID) -> bool:
        row = self._get_device_row(device_id)
        if row is None:
            return False
        self._session.delete(row)
        return True