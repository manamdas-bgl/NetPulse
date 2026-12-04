from collections.abc import Iterator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import get_session
from app.db.models import AlertRow
from app.device_ids import parse_device_id
from app.main import app
from scripts import seed_demo_alerts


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


def test_demo_alert_seed_is_repeatable_and_cleanup_is_scoped(
    client: TestClient,
    database_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for index in range(1, 9):
        response = client.post(
            "/devices",
            json={
                "name": f"seed-test-{index}",
                "device_type": "router",
                "ip_address": f"198.51.100.{index}",
            },
        )
        assert response.status_code == 201
    monkeypatch.setattr(seed_demo_alerts, "engine", database_engine)

    seeded, first_skipped = seed_demo_alerts.seed_demo_alerts()
    repeated, second_skipped = seed_demo_alerts.seed_demo_alerts()

    assert len(seeded) == 4
    assert first_skipped == 0
    assert repeated == []
    assert second_skipped == 4

    with Session(database_engine) as session:
        session.add(
            AlertRow(
                device_id=parse_device_id("RTR-201"),
                message="Existing non-demo alert",
                timestamp=datetime(2026, 12, 1, tzinfo=timezone.utc),
            )
        )
        session.commit()
        alerts_before_cleanup = session.scalars(select(AlertRow)).all()
    assert len(alerts_before_cleanup) == 5

    assert seed_demo_alerts.clean_demo_alerts() == 4
    with Session(database_engine) as session:
        remaining = session.scalars(select(AlertRow)).all()
    assert [(alert.message, alert.device_id) for alert in remaining] == [
        ("Existing non-demo alert", parse_device_id("RTR-201"))
    ]
