"""Run explicitly after deployment: create one test user, verify owned CRUD, remove test report."""

import argparse
import json
import secrets
import urllib.error
import urllib.request
import uuid
from typing import Any


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "base_url", help="HTTPS URL, or http://127.0.0.1:8000 for local testing"
    )
    arguments = parser.parse_args()
    base = arguments.base_url.rstrip("/")
    if not base.startswith(("https://", "http://127.0.0.1:", "http://localhost:")):
        parser.error("Use HTTPS for a remote server")

    def request(
        method: str, path: str, expected: int, body: object = None, token: str = ""
    ) -> Any:
        headers = {
            "Content-Type": "application/json",
            "X-Request-ID": "pcpulse-mvp-" + uuid.uuid4().hex[:12],
        }
        if token:
            headers["Authorization"] = "Bearer " + token
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            base + path, data=data, headers=headers, method=method
        )
        try:
            response = urllib.request.urlopen(req, timeout=15)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            status = response.code
            payload = response.read()
        if status != expected:
            raise RuntimeError(
                f"{method} {path}: expected {expected}, received {status}"
            )
        print(f"PASS {method} {path}: {status}")
        return json.loads(payload) if payload else None

    request("GET", "/health", 200)
    version = request("GET", "/version", 200)
    print("API version:", version["version"])
    credentials = {
        "username": "smoke_" + uuid.uuid4().hex[:20],
        "password": secrets.token_urlsafe(24),
    }
    request("POST", "/auth/register", 201, credentials)
    token = request("POST", "/auth/login", 200, credentials)["access_token"]
    path = ""
    try:
        request("GET", "/auth/me", 200, token=token)
        report = {
            "title": "Defense API check",
            "cpu_percent": 35,
            "gpu_percent": 70,
            "ram_percent": 45,
            "fps": 60,
            "duration_seconds": 10,
        }
        created = request("POST", "/api/v1/reports", 201, report, token)
        path = "/api/v1/reports/" + str(created["id"])
        request("GET", "/api/v1/reports?limit=1&offset=0", 200, token=token)
        request("GET", path, 200, token=token)
        request("GET", path, 401)
        report["title"] = "Updated defense check"
        updated = request("PUT", path, 200, report, token)
        if updated["title"] != report["title"]:
            raise RuntimeError("PUT did not persist the new title")
        request("DELETE", path, 204, token=token)
        request("GET", path, 404, token=token)
        path = ""
    finally:
        if path:
            request("DELETE", path, 204, token=token)
        request("POST", "/auth/logout", 204, token=token)
    request("GET", "/auth/me", 401, token=token)
    print(
        "PASS. Test report removed and session revoked. One test user remains; no password/token was printed."
    )


if __name__ == "__main__":
    main()
