import json
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from main import app
from settings import settings

client = TestClient(app)

UNREACHABLE_DATABASE_URL = "postgresql://127.0.0.1:1/postgres"


def test_root() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}


def test_version() -> None:
    response = client.get("/version")
    assert response.status_code == 200
    assert response.json() == {
        "version": app.version,
        "team": "PCPulse",
    }


def test_health_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "database": "ok",
    }


def test_health_database_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "database_url", UNREACHABLE_DATABASE_URL)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {
        "status": "unhealthy",
        "database": "unavailable",
    }


def test_migrations_applied() -> None:
    with psycopg.connect(settings.database_url, connect_timeout=3) as connection:
        rows = connection.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'"
        ).fetchall()

    tables = {row[0] for row in rows}
    assert {
        "alembic_version",
        "reports",
        "users",
        "auth_sessions",
        "measurement_reports",
    } <= tables


def test_orm_metadata_matches_migrations() -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from mvp import Base, database_engine

    with database_engine(settings.database_url).connect() as connection:
        differences = compare_metadata(
            MigrationContext.configure(connection), Base.metadata
        )
    assert differences == [], differences


def test_openapi_examples_and_validation_contract() -> None:
    schema = app.openapi()
    snapshot = json.loads(Path("docs/openapi.json").read_text(encoding="utf-8"))
    assert snapshot == schema
    for path in ("/auth/register", "/auth/login", "/api/v1/reports"):
        operation = schema["paths"][path]["post"]
        assert "example" in operation["requestBody"]["content"]["application/json"]
        assert "400" in operation["responses"]
        assert "422" not in operation["responses"]
    response = schema["paths"]["/api/v1/reports"]["get"]["responses"]["200"]
    assert response["content"]["application/json"]["example"]["limit"] == 20
