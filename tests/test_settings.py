import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = "postgresql://127.0.0.1:1/postgres"


def run_python(
    code: str,
    directory: Path,
    overrides: dict[str, str | None],
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(PROJECT_ROOT)
    environment["APP_ENV"] = "dev"
    environment["DATABASE_URL"] = TEST_DATABASE_URL
    environment.pop("DB_CONNECT_TIMEOUT", None)

    for name, value in overrides.items():
        if value is None:
            environment.pop(name, None)
        else:
            environment[name] = value

    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=directory,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_missing_database_url(tmp_path: Path) -> None:
    result = run_python(
        "import main",
        tmp_path,
        {"DATABASE_URL": None},
    )
    assert result.returncode != 0
    assert "database_url" in result.stderr
    assert "Field required" in result.stderr


@pytest.mark.parametrize(
    ("name", "value", "field"),
    [
        ("DATABASE_URL", "", "database_url"),
        ("APP_ENV", "invalid", "app_env"),
        ("LOG_LEVEL", "bogus", "log_level"),
        ("DB_CONNECT_TIMEOUT", "0", "db_connect_timeout"),
        ("DB_CONNECT_TIMEOUT", "-1", "db_connect_timeout"),
        ("DB_CONNECT_TIMEOUT", "31", "db_connect_timeout"),
        ("DB_CONNECT_TIMEOUT", "invalid", "db_connect_timeout"),
    ],
)
def test_invalid_settings(
    tmp_path: Path,
    name: str,
    value: str,
    field: str,
) -> None:
    result = run_python("import main", tmp_path, {name: value})
    assert result.returncode != 0
    assert field in result.stderr
    assert "input_value=" not in result.stderr


def test_production_documentation_disabled(tmp_path: Path) -> None:
    code = """
from fastapi.testclient import TestClient
from main import app

with TestClient(app) as client:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404

    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}
"""
    result = run_python(code, tmp_path, {"APP_ENV": "prod"})
    assert result.returncode == 0, result.stderr
