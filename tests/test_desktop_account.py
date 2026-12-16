"""Desktop account protocol checks without Windows sensors or Qt dependencies."""

import importlib
import io
import json
from unittest.mock import MagicMock
from urllib.error import HTTPError

import pytest

account = importlib.import_module(
    "PCPulse.windows.desktop.pcmonitor.server.uchetnaya_zapis"
)


def client():
    api = account.UchetnayaZapis("http://localhost:8000")
    api.opener = MagicMock()
    return api


def response(payload):
    reply = MagicMock()
    raw = b"" if payload is None else json.dumps(payload).encode()
    reply.__enter__.return_value.read.return_value = raw
    return reply


def failure(code):
    return HTTPError("http://localhost:8000", code, "error", {}, io.BytesIO())


def test_registration_login_and_me_use_bearer_only():
    api = client()
    user = {"id": 5, "username": "alice"}
    api.opener.open.side_effect = [
        response(user),
        response({"access_token": "session-example"}),
        response(user),
    ]
    assert api.voiti("alice", "example-password", register=True) == user
    requests = [call.args[0] for call in api.opener.open.call_args_list]
    assert [request.full_url for request in requests] == [
        "http://localhost:8000/auth/register",
        "http://localhost:8000/auth/login",
        "http://localhost:8000/auth/me",
    ]
    assert "Authorization" not in requests[0].headers
    assert "Authorization" not in requests[1].headers
    assert requests[2].headers["Authorization"] == "Bearer session-example"
    assert "X-pcpulse-token" not in requests[2].headers
    assert "X-pcpulse-installation" not in requests[2].headers
    assert json.loads(requests[0].data)["username"] == "alice"


@pytest.mark.parametrize(
    "username,password", [("ab", "long-password"), ("alice", "short")]
)
def test_invalid_credentials_do_not_send_requests(username, password):
    api = client()
    with pytest.raises(ValueError):
        api.voiti(username, password)
    api.opener.open.assert_not_called()


def test_failed_me_discards_partially_created_session():
    api = client()
    api.opener.open.side_effect = [
        response({"access_token": "session-example"}),
        failure(503),
    ]
    with pytest.raises(account.OshibkaAPI):
        api.voiti("alice", "example-password")
    assert api._token == ""
    assert api.user is None


def test_expired_session_clears_user_and_prevents_next_request():
    api = client()
    api._token, api.user = "expired-example", {"id": 1}
    api.opener.open.side_effect = failure(401)
    with pytest.raises(account.NuzhenVhod):
        api.spisok()
    assert api.user is None
    with pytest.raises(account.NuzhenVhod):
        api.spisok()
    assert api.opener.open.call_count == 1


@pytest.mark.parametrize("offline", [False, True])
def test_logout_clears_local_session_even_when_offline(offline):
    api = client()
    api._token, api.user = "session-example", {"id": 1}
    if offline:
        api.opener.open.side_effect = OSError("offline")
        with pytest.raises(account.OshibkaAPI):
            api.vyiti()
    else:
        api.opener.open.return_value = response(None)
        assert api.vyiti() is None
    request = api.opener.open.call_args.args[0]
    assert request.method == "POST"
    assert request.full_url.endswith("/auth/logout")
    assert api._token == "" and api.user is None


def test_report_crud_and_pagination_follow_server_contract():
    api = client()
    api._token = "session-example"
    report = {
        "id": 8,
        "user_id": 5,
        "title": "Session",
        "cpu_percent": 20,
        "gpu_percent": 30,
        "ram_percent": 40,
        "fps": None,
        "duration_seconds": 10,
    }
    body = {key: value for key, value in report.items() if key not in ("id", "user_id")}
    api.opener.open.side_effect = [
        response(report),
        response({"items": [report], "total": 21}),
        response(report),
        response(report),
        response(None),
    ]
    assert api.sohranit(body)["id"] == 8
    assert api.spisok(20)["total"] == 21
    assert api.prochitat(8) == report
    api.sohranit(body, 8)
    api.udalit(8)
    requests = [call.args[0] for call in api.opener.open.call_args_list]
    assert [request.method for request in requests] == [
        "POST",
        "GET",
        "GET",
        "PUT",
        "DELETE",
    ]
    assert requests[1].full_url.endswith("?limit=20&offset=20")
    assert all(
        request.headers["Authorization"] == "Bearer session-example"
        for request in requests
    )
    assert json.loads(requests[3].data) == body


@pytest.mark.parametrize(
    "payload", [{"items": [], "total": "bad"}, {"items": [{}], "total": 1}]
)
def test_malformed_report_pages_are_rejected(payload):
    api = client()
    api._token = "session-example"
    api.opener.open.return_value = response(payload)
    with pytest.raises(account.OshibkaAPI):
        api.spisok()


def test_server_error_body_is_not_shown_as_credentials_or_html():
    api = client()
    error = failure(400)
    error.fp = io.BytesIO(b"password=private-value <script>bad</script>")
    api.opener.open.side_effect = error
    with pytest.raises(account.OshibkaAPI) as caught:
        api.voiti("alice", "example-password")
    assert "private-value" not in str(caught.value)
    assert "script" not in str(caught.value)


def test_remote_http_and_redirects_are_rejected():
    with pytest.raises(ValueError):
        account.UchetnayaZapis("http://example.com")
    handler = account.BezPereadresatsii()
    assert (
        handler.redirect_request(None, None, 302, "redirect", {}, "https://example.com")
        is None
    )
