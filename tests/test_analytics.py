from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import get_session
from app.db.models import AlertRow
from app.device_ids import parse_device_id
from app.main import app


@pytest.fixture
def client(database_engine: Engine) -> Iterator[TestClient]:
    test_session_factory = sessionmaker(bind=database_engine)

    def override_get_session() -> Iterator[Session]:
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _create_device(
    client: TestClient, name: str, device_type: str, ip_address: str, status: str
) -> dict[str, str]:
    response = client.post(
        "/devices",
        json={
            "name": name,
            "device_type": device_type,
            "ip_address": ip_address,
            "status": status,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_device_analytics_returns_empty_counts(client: TestClient) -> None:
    response = client.get("/analytics/devices")
    assert response.status_code == 200
    assert response.json() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "devices_by_type": [
            {
                "device_type": device_type,
                "online_count": 0,
                "offline_count": 0,
                "total_count": 0,
            }
            for device_type in ("router", "switch", "server")
        ],
        "total_alerts": 0,
        "alert_counts_per_device": [],
        "repeated_alert_device_count": 0,
        "repeated_alert_devices": [],
        "latest_alerts": [],
    }


def test_device_analytics_groups_joins_and_selects_latest_alerts(
    database_engine: Engine, client: TestClient
) -> None:
    router_online = _create_device(
        client, "online-router", "router", "192.0.2.1", "online"
    )
    router_offline = _create_device(
        client, "offline-router", "router", "192.0.2.2", "offline"
    )
    switch_online = _create_device(
        client, "online-switch", "switch", "192.0.2.3", "online"
    )
    server_online = _create_device(
        client, "online-server", "server", "192.0.2.4", "online"
    )

    first_time = datetime(2026, 12, 1, tzinfo=timezone.utc)
    with Session(database_engine) as session:
        session.add_all(
            [
                AlertRow(
                    device_id=parse_device_id(router_online["device_id"]),
                    message="first alert",
                    timestamp=first_time,
                ),
                AlertRow(
                    device_id=parse_device_id(router_online["device_id"]),
                    message="latest alert",
                    timestamp=first_time + timedelta(minutes=1),
                ),
                AlertRow(
                    device_id=parse_device_id(router_offline["device_id"]),
                    message="offline alert",
                    timestamp=first_time + timedelta(seconds=30),
                ),
            ]
        )
        session.commit()

    response = client.get("/analytics/devices")
    assert response.status_code == 200
    analytics = response.json()
    assert (analytics["total_devices"], analytics["online_count"], analytics["offline_count"]) == (
        4,
        3,
        1,
    )
    assert analytics["devices_by_type"] == [
        {
            "device_type": "router",
            "online_count": 1,
            "offline_count": 1,
            "total_count": 2,
        },
        {
            "device_type": "switch",
            "online_count": 1,
            "offline_count": 0,
            "total_count": 1,
        },
        {
            "device_type": "server",
            "online_count": 1,
            "offline_count": 0,
            "total_count": 1,
        },
    ]
    assert analytics["total_alerts"] == 3
    counts = {
        row["device_id"]: row["alert_count"]
        for row in analytics["alert_counts_per_device"]
    }
    assert counts == {
        router_online["device_id"]: 2,
        router_offline["device_id"]: 1,
        switch_online["device_id"]: 0,
        server_online["device_id"]: 0,
    }
    assert analytics["repeated_alert_device_count"] == 1
    assert analytics["repeated_alert_devices"][0]["device_id"] == router_online[
        "device_id"
    ]
    assert [
        row["message"] for row in analytics["latest_alerts"]
    ] == ["latest alert", "offline alert"]
    assert analytics["latest_alerts"][0]["device_id"] == router_online["device_id"]
