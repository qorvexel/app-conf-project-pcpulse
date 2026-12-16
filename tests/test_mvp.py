"""API behavior against an isolated PostgreSQL schema initialized by Alembic."""

import json
import time
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from main import app
from mvp import LoginSession, User, database_engine, get_db, token_digest
from settings import settings


@pytest.fixture
def api() -> Iterator[TestClient]:
    engine = database_engine(settings.database_url)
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
    assert api.post("/auth/register", json=bad).status_code == 400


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
        == 400
    )
    assert api.get("/api/v1/reports?limit=101", headers=headers).status_code == 400
    assert api.get("/api/v1/reports?offset=-1", headers=headers).status_code == 400


def test_authenticated_requests_log_user_without_credentials(
    api: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    body, headers = account(api)
    user_id = api.get("/auth/me", headers=headers).json()["id"]
    capsys.readouterr()
    api.get("/api/v1/reports", headers={**headers, "X-Request-ID": "owner-log"})
    api.get("/api/v1/reports", headers={"X-Request-ID": "anonymous-log"})
    output = capsys.readouterr().out
    events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    owner = next(event for event in events if event["request_id"] == "owner-log")
    anonymous = next(
        event for event in events if event["request_id"] == "anonymous-log"
    )
    assert owner["user_id"] == user_id
    assert anonymous["user_id"] is None
    assert body["password"] not in output
    assert headers["Authorization"] not in output


def test_validation_errors_do_not_echo_passwords(api: TestClient) -> None:
    password = "private-test-password"
    response = api.post("/auth/register", json={"username": "!", "password": password})
    assert response.status_code == 400
    assert response.json()["detail"][0]["loc"] == ["body", "username"]
    assert password not in response.text
    assert "input" not in response.json()["detail"][0]
    malformed = api.post(
        "/auth/register", content="{", headers={"Content-Type": "application/json"}
    )
    assert malformed.status_code == 400
