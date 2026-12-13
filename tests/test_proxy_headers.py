import asyncio
import socket
import sys

import pytest
from uvicorn._types import (
    ASGIReceiveCallable,
    ASGIReceiveEvent,
    ASGISendCallable,
    ASGISendEvent,
    HTTPScope,
    Scope,
)
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from deploy import start_app


def test_launcher_trusts_only_resolved_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    executed: dict[str, object] = {}

    def resolve(host: str) -> str:
        assert host == "proxy"
        return "172.20.0.2"

    def execute(path: str, arguments: list[str]) -> None:
        executed.update(path=path, arguments=arguments)

    monkeypatch.setattr(start_app.socket, "gethostbyname", resolve)
    monkeypatch.setattr(start_app.os, "execv", execute)
    start_app.main()
    assert executed["path"] == sys.executable
    arguments = executed["arguments"]
    assert isinstance(arguments, list)
    assert arguments[-2:] == ["--forwarded-allow-ips", "172.20.0.2"]
    assert "--proxy-headers" in arguments
    assert "--no-access-log" in arguments
    assert "*" not in arguments


def test_launcher_stops_if_proxy_dns_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(host: str) -> str:
        raise socket.gaierror("proxy unavailable")

    def unexpected_exec(path: str, arguments: list[str]) -> None:
        pytest.fail("Uvicorn must not start without a resolved proxy")

    monkeypatch.setattr(start_app.socket, "gethostbyname", fail)
    monkeypatch.setattr(start_app.os, "execv", unexpected_exec)
    with pytest.raises(socket.gaierror):
        start_app.main()


@pytest.mark.parametrize(
    ("peer", "expected_scheme", "expected_client"),
    [
        ("172.20.0.2", "https", "198.51.100.9"),
        ("172.20.0.3", "http", "172.20.0.3"),
    ],
)
def test_forwarded_headers_require_trusted_peer(
    peer: str, expected_scheme: str, expected_client: str
) -> None:
    observed: dict[str, object] = {}

    async def application(
        scope: Scope, receive: ASGIReceiveCallable, send: ASGISendCallable
    ) -> None:
        assert scope["type"] == "http"
        assert scope["client"] is not None
        observed.update(scheme=scope["scheme"], client=scope["client"][0])

    async def receive() -> ASGIReceiveEvent:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: ASGISendEvent) -> None:
        pass

    scope: HTTPScope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "GET",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "root_path": "",
        "server": ("localhost", 8000),
        "scheme": "http",
        "client": (peer, 12345),
        "headers": [
            (b"x-forwarded-proto", b"https"),
            (b"x-forwarded-for", b"198.51.100.9"),
        ],
    }
    middleware = ProxyHeadersMiddleware(application, trusted_hosts="172.20.0.2")
    asyncio.run(middleware(scope, receive, send))
    assert observed == {"scheme": expected_scheme, "client": expected_client}
