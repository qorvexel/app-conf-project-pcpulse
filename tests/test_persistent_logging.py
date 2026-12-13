import json
import os
import subprocess
import sys
from pathlib import Path


def run_request(log_path: Path, request_id: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(
        DATABASE_URL="postgresql://127.0.0.1:1/postgres",
        APP_ENV="prod",
        LOG_LEVEL="INFO",
        LOG_FILE=str(log_path),
        PYTHONUTF8="1",
        TEST_REQUEST_ID=request_id,
    )
    return subprocess.run(
        [
            sys.executable,
            "-c",
            """
import os
from fastapi.testclient import TestClient
from main import app

with TestClient(app) as client:
    response = client.get(
        "/version",
        headers={"X-Request-ID": os.environ["TEST_REQUEST_ID"]},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == os.environ["TEST_REQUEST_ID"]
""",
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )


def test_json_survives_process_restart(tmp_path: Path) -> None:
    log_path = tmp_path / "logs" / "app.jsonl"

    first = run_request(log_path, "before-restart")
    first_events = [
        json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
    ]
    first_event = next(
        event for event in first_events if event["request_id"] == "before-restart"
    )
    assert first_event["status"] == 200
    assert first_event["path"] == "/version"
    assert first_event["method"] == "GET"
    assert first_event["level"] == "info"
    assert first_event["timestamp"]
    assert first_event in [
        json.loads(line) for line in first.stdout.splitlines() if line.startswith("{")
    ]

    run_request(log_path, "after-restart")
    events = [
        json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
    ]
    ids = {event["request_id"] for event in events}
    assert {"before-restart", "after-restart"} <= ids


def test_file_rotation_is_bounded(tmp_path: Path) -> None:
    log_path = tmp_path / "app.jsonl"
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", TEST_LOG_PATH=str(log_path))
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """
import json
import logging
import os
from persistent_logging import configure_file_logger

configure_file_logger(
    os.environ["TEST_LOG_PATH"], "INFO", max_bytes=120, backup_count=2
)
logger = logging.getLogger("pcpulse")
for index in range(20):
    logger.info(json.dumps({"index": index, "padding": "x" * 40}))
logging.shutdown()
""",
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=30,
    )
    assert len(result.stdout.splitlines()) == 20
    files = sorted(tmp_path.glob("app.jsonl*"))
    assert {path.name for path in files} == {
        "app.jsonl",
        "app.jsonl.1",
        "app.jsonl.2",
    }
    for path in files:
        assert path.stat().st_size <= 120
        for line in path.read_text(encoding="utf-8").splitlines():
            assert isinstance(json.loads(line)["index"], int)

    current = log_path.read_text(encoding="utf-8").splitlines()
    assert json.loads(current[-1])["index"] == 19
