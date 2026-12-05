from collections.abc import Iterator
from pathlib import Path
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.db import database
from app.db.database import Base
import app.main
from app.db.models import UserRow
from app.security import create_access_token, hash_password


@pytest.fixture(autouse=True)
def database_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    try:
        Base.metadata.create_all(bind=engine)
        monkeypatch.setattr(database, "engine", engine)
        monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
        monkeypatch.setattr(app.main, "engine", engine)
        with sessionmaker(bind=engine)() as session:
            session.add(
                UserRow(
                    username="test-admin",
                    hashed_password=hash_password("test-password"),
                    role="admin",
                    is_active=True,
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )
            session.commit()

        admin_token = create_access_token("test-admin", "admin")
        original_request = TestClient.request

        def authenticated_request(
            test_client: TestClient, *args, **kwargs
        ):
            headers = dict(kwargs.pop("headers", None) or {})
            if "Authorization" not in headers:
                headers["Authorization"] = f"Bearer {admin_token}"
                try:
                    with database.SessionLocal() as session:
                        if session.query(UserRow).filter(
                            UserRow.username == "test-admin"
                        ).first() is None:
                            session.add(
                                UserRow(
                                    username="test-admin",
                                    hashed_password=hash_password("test-password"),
                                    role="admin",
                                    is_active=True,
                                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                                )
                            )
                            session.commit()
                except RuntimeError:
                    pass
            return original_request(test_client, *args, headers=headers, **kwargs)

        monkeypatch.setattr(TestClient, "request", authenticated_request)
        yield engine
    finally:
        engine.dispose()