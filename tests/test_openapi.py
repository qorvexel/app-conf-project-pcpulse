import json
from pathlib import Path

from main import app


def test_openapi_snapshot_matches_app() -> None:
    snapshot = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
    expected = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
    assert snapshot.read_text(encoding="utf-8") == expected


def test_openapi_documents_json_examples() -> None:
    for path in app.openapi()["paths"].values():
        for operation in path.values():
            for parameter in operation.get("parameters", []):
                assert "example" in parameter
            if "requestBody" in operation:
                request = operation["requestBody"]["content"]["application/json"]
                assert "example" in request
            for status, response in operation["responses"].items():
                if status != "204":
                    assert "example" in response["content"]["application/json"]
