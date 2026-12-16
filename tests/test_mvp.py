"""API behavior against migrated PostgreSQL in CI; isolated SQLite fallback locally."""

import os
import time
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from main import app
from mvp import Base, LoginSession, User, get_db, token_digest
from settings import settings


@pytest.fixture
def api() -> Iterator[TestClient]:
    url = os.environ.get("MVP_TEST_DATABASE_URL", settings.database_url)
    if url.startswith("sqlite"):
        engine = create_engine(
            url, connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        event.listen(
            engine,
            "connect",
            lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"),
        )
        Base.metadata.create_all(engine)
    else:
        from mvp import database_engine

        engine = database_engine(url)
    # All requests share an outer transaction. No fixture truncates existing data.
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as db:

            def override() -> Iterator[Session]:
                yield db

            app.dependency_overrides[get_db] = override
            with TestClient(app) as client:
                yield client
            app.dependency_overrides.pop(get_db)
        transaction.rollback()
    if url.startswith("sqlite"):
        engine.dispose()


def account(api: TestClient) -> tuple[dict[str, str], dict[str, str]]:
    body = {
        "username": "u_" + uuid.uuid4().hex[:20],
        "password": "temporary-test-password",
    }
    response = api.post("/auth/register", json=body)
    assert response.status_code == 201
    assert "password_hash" not in response.json()
    token = api.post("/auth/login", json=body)
    assert token.status_code == 200
    assert token.json()["expires_in"] == 86400
    return body, {"Authorization": "Bearer " + token.json()["access_token"]}


def report(title: str = "Game session") -> dict[str, str | int]:
    return {
        "title": title,
        "cpu_percent": 40,
        "gpu_percent": 80,
        "ram_percent": 50,
        "fps": 60,
        "duration_seconds": 120,
    }


def test_registration_login_and_revocation(api: TestClient) -> None:
    body, headers = account(api)
    assert api.get("/auth/me", headers=headers).json()["username"] == body["username"]
    assert (
        api.post(
            "/auth/register", json={**body, "username": body["username"].upper()}
        ).status_code
        == 409
    )
    assert (
        api.post(
            "/auth/login", json={**body, "password": "incorrect-password"}
        ).status_code
        == 401
    )
    assert (
        api.post("/auth/login", json={**body, "username": "unknown_user"}).status_code
        == 401
    )
    assert api.get("/auth/me").status_code == 401
    assert (
        api.get("/auth/me", headers={"Authorization": "Bearer invalid"}).status_code
        == 401
    )
    assert (
        api.get(
            "/auth/me", headers={"Authorization": "Bearer " + "x" * 129}
        ).status_code
        == 401
    )
    assert api.post("/auth/logout", headers=headers).status_code == 204
    assert api.get("/auth/me", headers=headers).status_code == 401


def test_session_storage_and_expiry(api: TestClient) -> None:
    body, headers = account(api)
    dependency = app.dependency_overrides[get_db]
    db = next(dependency())
    user = db.scalar(select(User).where(User.username == body["username"]))
    assert user is not None
    assert body["password"] not in user.password_hash
    assert len(user.password_hash.split(":")[0]) == 32
    token = headers["Authorization"].split()[1]
    session = db.get(LoginSession, token_digest(token))
    assert session is not None
    assert session.token_hash != token
    session.expires_at = int(time.time()) - 1
    db.commit()
    assert api.get("/auth/me", headers=headers).status_code == 401


def test_owned_crud_pagination_and_conflicts(api: TestClient) -> None:
    _, owner = account(api)
    _, other = account(api)
    first = api.post("/api/v1/reports", headers=owner, json=report())
    assert first.status_code == 201
    data = first.json()
    path = f"/api/v1/reports/{data['id']}"
    assert data["cpu_percent"] == 40
    assert api.get(path, headers=owner).json() == data
    second = api.post("/api/v1/reports", headers=owner, json=report("Second session"))
    assert second.status_code == 201
    page = api.get("/api/v1/reports?limit=1&offset=1", headers=owner).json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert page["items"][0]["id"] == second.json()["id"]
    assert api.get("/api/v1/reports", headers=other).json()["total"] == 0
    assert api.post("/api/v1/reports", headers=owner, json=report()).status_code == 409
    assert api.post("/api/v1/reports", headers=other, json=report()).status_code == 201
    for method in ("get", "put", "delete"):
        payload = report() if method == "put" else None
        assert api.request(method, path, headers=other, json=payload).status_code == 404
        assert api.request(method, path, json=payload).status_code == 401
    changed = report("Renamed session")
    changed["fps"] = 144
    assert api.put(path, headers=owner, json=changed).json()["fps"] == 144
    assert (
        api.put(path, headers=owner, json=report("Second session")).status_code == 409
    )
    assert api.get(path, headers=owner).json()["title"] == "Renamed session"
    assert api.delete(path, headers=owner).status_code == 204
    assert api.get(path, headers=owner).status_code == 404
    assert api.delete(path, headers=owner).status_code == 404
    assert api.post("/api/v1/reports", json=report()).status_code == 401


@pytest.mark.parametrize(
    "bad",
    [
        {"username": "x", "password": "123"},
        {"username": "test_user", "password": "123"},
        {"username": "test user", "password": "long-password"},
    ],
)
def test_invalid_registration(api: TestClient, bad: dict[str, str]) -> None:
    assert api.post("/auth/register", json=bad).status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [
        ("cpu_percent", 101),
        ("ram_percent", -1),
        ("gpu_percent", "50"),
        ("fps", -1),
        ("title", "   "),
        ("duration_seconds", -1),
    ],
)
def test_invalid_report(api: TestClient, field: str, value: str | int) -> None:
    _, headers = account(api)
    assert (
        api.post(
            "/api/v1/reports", headers=headers, json={**report(), field: value}
        ).status_code
        == 422
    )
    assert api.get("/api/v1/reports?limit=101", headers=headers).status_code == 422
    assert api.get("/api/v1/reports?offset=-1", headers=headers).status_code == 422
