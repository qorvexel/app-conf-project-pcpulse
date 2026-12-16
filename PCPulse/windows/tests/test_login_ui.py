"""Drive the real desktop login dialog against the migrated PostgreSQL API."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "PCPulse/windows/desktop"))

from pcmonitor.interfeis.okno_vhoda import OknoVhoda
from pcmonitor.nastroiki import Nastroiki
from pcmonitor.server.avtorizatsiya import Avtorizatsiya
from pcmonitor.server.hranilishche import Hranilishche
from pcmonitor.server.svyaz_s_serverom import OshibkaAPI

PASSWORD = "local-ci-passphrase"  # pragma: allowlist secret


@pytest.fixture(scope="session")
def qt():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="session")
def api(tmp_path_factory):
    dsn = make_url(os.environ["DATABASE_URL"])
    assert dsn.get_backend_name() == "postgresql"
    assert dsn.host in {"localhost", "127.0.0.1", "::1"}, "Use disposable local PostgreSQL"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    log = tmp_path_factory.mktemp("desktop-api") / "uvicorn.log"
    with log.open("wb") as out:
        proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
             "--port", str(port), "--no-access-log"],
            cwd=ROOT, stdout=out, stderr=subprocess.STDOUT,
            env={**os.environ, "APP_ENV": "dev"},
        )
        try:
            stop = time.monotonic() + 15
            while proc.poll() is None and time.monotonic() < stop:
                try:
                    with urlopen(url + "/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.1)
            else:
                pytest.fail("Test API is not healthy:\n" + log.read_text(encoding="utf-8"))
            yield url
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


@pytest.fixture
def open_dialog(qt, tmp_path):
    windows = []

    def make(url):
        dialog = OknoVhoda(
            Nastroiki(config_file=tmp_path / "config.ini", server_url=url + "/desktop",
                      auth_url=url)
        )
        windows.append(dialog)
        dialog.show()
        qt.processEvents()
        return dialog

    yield make
    for dialog in windows:
        if dialog.zadacha is not None:
            dialog.zadacha.wait(22_000)
            qt.processEvents()
        dialog.close()


def submit(dialog, username, *, register=False, password=PASSWORD, confirm=None):
    dialog.vkladki.setCurrentIndex(int(register))
    dialog.pole_logina.setText(username)
    dialog.pole_parolya.setText(password)
    if register:
        dialog.povtor_parolya.setText(password if confirm is None else confirm)
    QTest.mouseClick(dialog.knopka_vhoda, Qt.MouseButton.LeftButton)
    deadline = time.monotonic() + 12
    while dialog.zadacha is not None and time.monotonic() < deadline:
        QTest.qWait(20)
    assert dialog.zadacha is None, "Login window did not finish its request"


def account():
    return "ci_" + uuid4().hex[:22]


def accepted(dialog):
    assert dialog.result() == QDialog.DialogCode.Accepted, dialog.soobshchenie.text()
    assert dialog.nastroiki.auth_token
    assert not dialog.pole_parolya.text()
    assert not dialog.povtor_parolya.text()
    return dialog.nastroiki


def test_default_addresses():
    settings = Nastroiki()
    assert settings.auth_url == "https://48-102-160-127.sslip.io"
    assert settings.server_url == settings.auth_url + "/desktop"


def test_password_confirmation_blocks_request(open_dialog):
    dialog = open_dialog("http://127.0.0.1:1")
    submit(dialog, account(), register=True, confirm="another-passphrase")
    assert dialog.soobshchenie.text() == "Пароли не совпадают."
    assert not dialog.nastroiki.auth_token


def test_register_and_log_in_again(api, open_dialog):
    username = account()
    register = open_dialog(api)
    submit(register, username, register=True)
    first = accepted(register)
    assert register.login == username
    login = open_dialog(api)
    submit(login, username)
    second = accepted(login)
    assert login.login == username
    assert first.auth_token != second.auth_token
    assert not second.config_file.exists() or second.auth_token not in second.config_file.read_text()


def test_wrong_password(api, open_dialog):
    username = account()
    register = open_dialog(api)
    submit(register, username, register=True)
    accepted(register)
    login = open_dialog(api)
    submit(login, username, password="wrong-ci-passphrase")
    assert "Неверный логин или пароль" in login.soobshchenie.text()
    assert not login.nastroiki.auth_token
    assert not login.pole_parolya.text()


def test_duplicate_registration(api, open_dialog):
    username = account()
    first = open_dialog(api)
    submit(first, username, register=True)
    accepted(first)
    second = open_dialog(api)
    submit(second, username, register=True)
    assert "логин уже занят" in second.soobshchenie.text()
    assert not second.nastroiki.auth_token
    assert not second.pole_parolya.text()
    assert not second.povtor_parolya.text()


def test_desktop_storage_and_logout(api, open_dialog):
    a, b = open_dialog(api), open_dialog(api)
    for dialog in (a, b):
        submit(dialog, account(), register=True)
        accepted(dialog)
    owner = Hranilishche(a.nastroiki)
    other = Hranilishche(b.nastroiki)
    owner.sohranit_profil({"case": "ATX"}, {})
    assert owner.profile()["case"] == "ATX"
    assert "case" not in other.profile()
    sid = uuid4().hex
    owner.sohranit_otchet(
        sid, 1,
        {"game": {"name": "CI game", "recommended": ""}, "context": {"hardware": {}},
         "statistics": {}, "duration_seconds": 10},
        [],
    )
    assert [item["id"] for item in owner.history()[0]] == [sid]
    assert owner.otchet(sid)["game"]["name"] == "CI game"
    assert not other.history()[0]
    with pytest.raises(OshibkaAPI, match="не найден"):
        other.otchet(sid)
    logout = Avtorizatsiya(a.nastroiki)
    logout.vyiti()
    assert not logout.auth_token
    with pytest.raises(OshibkaAPI, match="Сеанс заверш"):
        owner.profile()
