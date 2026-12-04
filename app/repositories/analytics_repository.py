from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    DeviceAlertCount,
    DeviceAnalyticsResponse,
    DeviceTypeAnalytics,
    LatestDeviceAlert,
)

_DEVICE_TYPES = ("router", "switch", "server")


class SQLAlchemyAnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_device_analytics(self) -> DeviceAnalyticsResponse:
        total_devices = self._session.scalar(
            select(func.count()).select_from(DeviceRow)
        ) or 0
        supported_types = or_(
            *(DeviceRow.device_type == device_type for device_type in _DEVICE_TYPES)
        )
        online_count = self._session.scalar(
            select(func.count())
            .select_from(DeviceRow)
            .where(and_(DeviceRow.status == "online", supported_types))
        ) or 0
        offline_count = self._session.scalar(
            select(func.count())
            .select_from(DeviceRow)
            .where(and_(DeviceRow.status == "offline", supported_types))
        ) or 0

        grouped_type_status = self._session.execute(
            select(DeviceRow.device_type, DeviceRow.status, func.count())
            .group_by(DeviceRow.device_type, DeviceRow.status)
        ).all()
        type_counts = {
            device_type: {"online": 0, "offline": 0}
            for device_type in _DEVICE_TYPES
        }
        for device_type, status, count in grouped_type_status:
            if device_type in type_counts and status in type_counts[device_type]:
                type_counts[device_type][status] = count
        devices_by_type = [
            DeviceTypeAnalytics(
                device_type=device_type,
                online_count=counts["online"],
                offline_count=counts["offline"],
                total_count=counts["online"] + counts["offline"],
            )
            for device_type, counts in type_counts.items()
        ]

        total_alerts = self._session.scalar(
            select(func.count()).select_from(AlertRow)
        ) or 0
        alert_count = func.count(AlertRow.id).label("alert_count")
        alert_counts_statement = (
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
                alert_count,
            )
            .select_from(DeviceRow)
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
            )
            .order_by(DeviceRow.device_id)
        )
        alert_counts = [
            DeviceAlertCount(**row)
            for row in self._session.execute(alert_counts_statement).mappings()
        ]

        repeated_statement = (
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
                alert_count,
            )
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
            )
            .having(func.count(AlertRow.id) > 1)
            .order_by(func.count(AlertRow.id).desc(), DeviceRow.device_id)
        )
        repeated_alert_devices = [
            DeviceAlertCount(**row)
            for row in self._session.execute(repeated_statement).mappings()
        ]

        # Alert timestamps are stored as UTC ISO strings, so their text order is chronological.
        latest_alert_id = (
            select(AlertRow.id)
            .where(AlertRow.device_id == DeviceRow.device_id)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
            .limit(1)
            .correlate(DeviceRow)
            .scalar_subquery()
        )
        latest_statement = (
            select(
                AlertRow.id,
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
                AlertRow.message,
                AlertRow.timestamp,
            )
            .join(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .where(AlertRow.id == latest_alert_id)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        )
        latest_alerts = [
            LatestDeviceAlert(**row)
            for row in self._session.execute(latest_statement).mappings()
        ]

        return DeviceAnalyticsResponse(
            total_devices=total_devices,
            online_count=online_count,
            offline_count=offline_count,
            devices_by_type=devices_by_type,
            total_alerts=total_alerts,
            alert_counts_per_device=alert_counts,
            repeated_alert_device_count=len(repeated_alert_devices),
            repeated_alert_devices=repeated_alert_devices,
            latest_alerts=latest_alerts,
        )
