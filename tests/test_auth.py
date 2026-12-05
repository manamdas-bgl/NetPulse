from datetime import datetime, timedelta, timezone
from collections.abc import Iterator

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import Engine

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.database import get_session
from app.db.models import UserRow
from app.security import create_access_token, hash_password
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


def _seed_user(database_engine: Engine, username: str, role: str) -> None:
    with Session(database_engine) as session:
        session.add(
            UserRow(
                username=username,
                hashed_password=hash_password("secure-viewer-password"),
                role=role,
                is_active=True,
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        session.commit()


def test_login_profile_and_admin_write(client: TestClient, database_engine: Engine) -> None:
    login = client.post(
        "/auth/login",
        json={"username": "test-admin", "password": "test-password"},
        headers={"Authorization": ""},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/me", headers=headers).json()["role"] == "admin"
    assert client.post(
        "/devices",
        headers=headers,
        json={"name": "secure-router", "device_type": "router", "ip_address": "192.0.2.99"},
    ).status_code == 201


@pytest.mark.parametrize(
    "headers",
    [
        {"Authorization": "Bearer not-a-token"},
        {"Authorization": "Basic credentials"},
    ],
)
def test_missing_and_invalid_tokens_return_401(
    client: TestClient, headers: dict[str, str]
) -> None:
    response = client.get("/devices", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_viewer_read_allowed_but_write_forbidden(
    client: TestClient, database_engine: Engine
) -> None:
    _seed_user(database_engine, "test-viewer", "viewer")
    token = create_access_token("test-viewer", "viewer")
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/devices", headers=headers).status_code == 200
    assert client.post(
        "/devices",
        headers=headers,
        json={"name": "viewer-router", "device_type": "router", "ip_address": "192.0.2.98"},
    ).status_code == 403


def test_expired_and_tampered_tokens_return_401(client: TestClient) -> None:
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {"sub": "test-admin", "iat": now - timedelta(minutes=31), "exp": now - timedelta(minutes=1)},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )
    tampered = create_access_token("test-admin", "admin")[:-1] + "x"
    for token in (expired, tampered):
        response = client.get(
            "/devices",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401


def test_inactive_and_deleted_users_are_rejected(
    client: TestClient, database_engine: Engine
) -> None:
    with Session(database_engine) as session:
        inactive = UserRow(
            username="inactive-user",
            hashed_password=hash_password("inactive-password"),
            role="viewer",
            is_active=False,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        session.add(inactive)
        session.commit()
    inactive_token = create_access_token("inactive-user", "viewer")
    assert client.get(
        "/devices",
        headers={"Authorization": f"Bearer {inactive_token}"},
    ).status_code == 401

    deleted_token = create_access_token("deleted-user", "viewer")
    assert client.get(
        "/devices",
        headers={"Authorization": f"Bearer {deleted_token}"},
    ).status_code == 401


def test_security_headers_and_restricted_cors(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

    blocked = client.get("/health", headers={"Origin": "https://malicious.example"})
    assert "access-control-allow-origin" not in blocked.headers


def test_duplicate_username_is_rejected(database_engine: Engine) -> None:
    _seed_user(database_engine, "unique-user", "viewer")
    with pytest.raises(Exception):
        with Session(database_engine) as session:
            session.add(
                UserRow(
                    username="unique-user",
                    hashed_password=hash_password("another-password"),
                    role="viewer",
                    is_active=True,
                    created_at=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )
            session.commit()
