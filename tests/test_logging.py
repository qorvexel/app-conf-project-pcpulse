import json

import pytest
from fastapi.testclient import TestClient

from main import app


def test_request_id_is_returned_and_logged(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with TestClient(app) as client:
        response = client.get(
            "/version", headers={"X-Request-ID": "pcpulse-test-request"}
        )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "pcpulse-test-request"
    events = [
        json.loads(line)
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("{")
    ]
    event = next(item for item in events if item["event"] == "request finished")
    assert event["request_id"] == "pcpulse-test-request"
    assert event["method"] == "GET"
    assert event["path"] == "/version"
    assert event["status"] == 200
    assert event["level"] == "info"
    assert event["timestamp"]


def test_invalid_request_id_is_replaced() -> None:
    with TestClient(app) as client:
        response = client.get("/version", headers={"X-Request-ID": "invalid id"})

    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    assert request_id != "invalid id"
    assert len(request_id) == 32
    assert all(character in "0123456789abcdef" for character in request_id)
