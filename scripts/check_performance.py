"""Measure an isolated local API with 100 concurrent authenticated readers."""

import argparse
import concurrent.futures
import contextlib
import json
import math
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", required=True)
    args = parser.parse_args()
    assert args.local
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as server_log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--no-access-log",
            ],
            stdout=server_log,
            stderr=subprocess.STDOUT,
        )
        token = ""

        def request(path: str, method: str = "GET", body: object = None) -> object:
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + token
            data = json.dumps(body).encode() if body is not None else None
            req = urllib.request.Request(
                base + path, data=data, headers=headers, method=method
            )
            with urllib.request.urlopen(req, timeout=15) as response:
                raw = response.read()
                return json.loads(raw) if raw else None

        try:
            deadline = time.monotonic() + 30
            while True:
                try:
                    request("/health")
                    break
                except (OSError, urllib.error.URLError):
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Local API did not become healthy") from None
                    time.sleep(0.1)
            credentials = {
                "username": "perf_" + secrets.token_hex(8),
                "password": secrets.token_urlsafe(24),
            }
            request("/auth/register", "POST", credentials)
            login = request("/auth/login", "POST", credentials)
            assert isinstance(login, dict)
            token = login["access_token"]
            body = {
                "title": "Performance sample",
                "cpu_percent": 40,
                "gpu_percent": 80,
                "ram_percent": 50,
                "fps": 60,
            }
            report = request("/api/v1/reports", "POST", body)
            assert isinstance(report, dict)
            barrier = threading.Barrier(100)

            def reader(_: int) -> list[float]:
                barrier.wait(timeout=30)
                timings = []
                for _ in range(3):
                    start = time.perf_counter()
                    page = request("/api/v1/reports?limit=20&offset=0")
                    assert isinstance(page, dict) and page["total"] == 1
                    timings.append((time.perf_counter() - start) * 1000)
                return timings

            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=100) as executor:
                    groups = list(executor.map(reader, range(100)))
                timings = sorted(value for group in groups for value in group)
                p95 = timings[math.ceil(0.95 * len(timings)) - 1]
                result = {
                    "environment": "isolated local API and test PostgreSQL",
                    "endpoint": "GET /api/v1/reports?limit=20&offset=0",
                    "clients": 100,
                    "requests": len(timings),
                    "errors": 0,
                    "p95_ms": round(p95, 2),
                    "target_ms": 500,
                    "meets_target": p95 <= 500,
                }
                print(json.dumps(result, sort_keys=True))
                return 0
            finally:
                with contextlib.suppress(OSError, urllib.error.URLError):
                    request(f"/api/v1/reports/{report['id']}", "DELETE")
                    request("/auth/logout", "POST")
        except Exception:
            server_log.seek(0)
            for line in server_log:
                if "QueuePool" in line or "TimeoutError" in line:
                    print(line.rstrip(), file=sys.stderr)
            raise
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
