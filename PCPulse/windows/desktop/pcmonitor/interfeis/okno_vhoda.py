import re
from dataclasses import replace

from PySide6.QtCore import QThread, Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QLabel, QLineEdit, QPushButton, QTabBar, QVBoxLayout,
)

from ..server.svyaz_s_serverom import OshibkaAPI
from ..server.avtorizatsiya import Avtorizatsiya
from .elementy_okna import znachok_programmy


class ZaprosVhoda(QThread):
    # Выполняет сетевой запрос отдельно, чтобы окно продолжало отвечать.
    def __init__(self, nastroiki, registratsiya, dannye, parent):
        super().__init__(parent)
        self.nastroiki, self.registratsiya, self.dannye = nastroiki, registratsiya, dannye
        self.otvet = None
        self.oshibka = ""

    def run(self):
        try:
            self.otvet = Avtorizatsiya(self.nastroiki).voiti(
                self.dannye["login"], self.dannye["password"], self.registratsiya
            )
        except OshibkaAPI as oshibka:
            self.oshibka = str(oshibka)
        finally:
            self.dannye.clear()


class OknoVhoda(QDialog):
    # Создаёт обычное окно входа с переключением на регистрацию.
    def __init__(self, nastroiki):
        super().__init__()
        self.nastroiki = nastroiki
        self.login = ""
        self.zadacha = None
        self.setWindowTitle("PCPulse — вход в аккаунт")
        self.setWindowIcon(znachok_programmy())
        self.setMinimumWidth(420)
        self.resize(460, 570)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        razmetka = QVBoxLayout(self)
        razmetka.setContentsMargins(32, 28, 32, 28)
        razmetka.setSpacing(12)
        nazvanie = QLabel("PCPulse")
        nazvanie.setObjectName("title")
        razmetka.addWidget(nazvanie)
        self.podpis = QLabel("Войдите, чтобы начать работу")
        self.podpis.setObjectName("muted")
        razmetka.addWidget(self.podpis)
        self.vkladki = QTabBar()
        self.vkladki.setExpanding(True)
        self.vkladki.addTab("Вход")
        self.vkladki.addTab("Регистрация")
        razmetka.addWidget(self.vkladki)
        razmetka.addWidget(QLabel("Логин"))
        self.pole_logina = QLineEdit()
        self.pole_logina.setPlaceholderText("Латинские буквы, цифры и _")
        self.pole_logina.setMaxLength(32)
        self.pole_logina.setClearButtonEnabled(True)
        razmetka.addWidget(self.pole_logina)
        razmetka.addWidget(QLabel("Пароль"))
        self.pole_parolya = QLineEdit()
        self.pole_parolya.setPlaceholderText("От 10 до 128 символов")
        self.pole_parolya.setMaxLength(128)
        self.pole_parolya.setEchoMode(QLineEdit.EchoMode.Password)
        razmetka.addWidget(self.pole_parolya)
        self.podpis_povtora = QLabel("Повторите пароль")
        razmetka.addWidget(self.podpis_povtora)
        self.povtor_parolya = QLineEdit()
        self.povtor_parolya.setMaxLength(128)
        self.povtor_parolya.setEchoMode(QLineEdit.EchoMode.Password)
        self.povtor_parolya.setPlaceholderText("Ещё раз введите пароль")
        razmetka.addWidget(self.povtor_parolya)
        self.pokaz_parolya = QCheckBox("Показать пароль")
        self.pokaz_parolya.toggled.connect(self.pokazat_parol)
        razmetka.addWidget(self.pokaz_parolya)
        self.soobshchenie = QLabel()
        self.soobshchenie.setWordWrap(True)
        self.soobshchenie.setMinimumHeight(44)
        self.soobshchenie.setStyleSheet("color: #ff9090;")
        razmetka.addWidget(self.soobshchenie)
        self.knopka_vhoda = QPushButton("Войти")
        self.knopka_vhoda.setObjectName("primary")
        self.knopka_vhoda.setDefault(True)
        self.knopka_vhoda.clicked.connect(self.otpravit)
        razmetka.addWidget(self.knopka_vhoda)
        podskazka = QLabel("Аккаунт хранится на сервере PCPulse.\nПароль потребуется при каждом запуске.")
        podskazka.setObjectName("muted")
        podskazka.setWordWrap(True)
        razmetka.addWidget(podskazka)
        razmetka.addStretch()
        self.vkladki.currentChanged.connect(self.smenit_vkladku)
        self.smenit_vkladku(0)
        self.pole_logina.setFocus()

    # Меняет поля формы и убирает ранее введённый пароль.
    def smenit_vkladku(self, nomer):
        self.podpis_povtora.setVisible(nomer == 1)
        self.povtor_parolya.setVisible(nomer == 1)
        self.pole_parolya.clear()
        self.povtor_parolya.clear()
        self.pokaz_parolya.setChecked(False)
        self.soobshchenie.clear()
        self.knopka_vhoda.setText("Зарегистрироваться" if nomer else "Войти")
        self.podpis.setText("Создайте аккаунт PCPulse" if nomer else "Войдите, чтобы начать работу")

    # Показывает или скрывает оба поля пароля.
    def pokazat_parol(self, pokazat):
        rezhim = QLineEdit.EchoMode.Normal if pokazat else QLineEdit.EchoMode.Password
        self.pole_parolya.setEchoMode(rezhim)
        self.povtor_parolya.setEchoMode(rezhim)

    # Проверяет форму и запускает запрос.
    def otpravit(self):
        if self.zadacha is not None:
            return
        login = self.pole_logina.text().strip().casefold()
        parol = self.pole_parolya.text()
        registratsiya = self.vkladki.currentIndex() == 1
        if not self.nastroiki.auth_url:
            self.soobshchenie.setText("В этой сборке не задан сервер PCPulse. Скачайте актуальную версию приложения.")
            return
        if not re.fullmatch(r"[a-z0-9_]{3,32}", login):
            self.soobshchenie.setText("Логин: от 3 до 32 латинских букв, цифр или знаков _.")
            self.pole_logina.setFocus()
            return
        if not 10 <= len(parol) <= 128 or not parol.strip():
            self.soobshchenie.setText("Пароль должен содержать от 10 до 128 символов.")
            self.pole_parolya.setFocus()
            return
        if registratsiya and parol != self.povtor_parolya.text():
            self.soobshchenie.setText("Пароли не совпадают.")
            self.povtor_parolya.setFocus()
            return
        self.ustanovit_ozhidanie(True)
        self.soobshchenie.setText("Создание аккаунта…" if registratsiya else "Вход…")
        self.zadacha = ZaprosVhoda(self.nastroiki, registratsiya, {"login": login, "password": parol}, self)
        self.zadacha.finished.connect(self.zavershit_vhod)
        self.zadacha.start()

    # Не даёт повторно отправить форму во время запроса.
    def ustanovit_ozhidanie(self, ozhidanie):
        for pole in (self.vkladki, self.pole_logina, self.pole_parolya,
                     self.povtor_parolya, self.pokaz_parolya, self.knopka_vhoda):
            pole.setEnabled(not ozhidanie)

    # Открывает приложение только после подтверждения сервера.
    def zavershit_vhod(self):
        zadacha = self.zadacha
        self.zadacha = None
        self.ustanovit_ozhidanie(False)
        self.pole_parolya.clear()
        self.povtor_parolya.clear()
        self.pokaz_parolya.setChecked(False)
        otvet = zadacha.otvet
        zadacha.deleteLater()
        if zadacha.oshibka:
            self.soobshchenie.setText(zadacha.oshibka)
            self.pole_parolya.setFocus()
            return
        if not isinstance(otvet, dict) or not isinstance(otvet.get("access_token"), str) or not otvet["access_token"] or not isinstance(otvet.get("login"), str):
            self.soobshchenie.setText("Сервер вернул неверный ответ при входе.")
            return
        self.nastroiki = replace(self.nastroiki, auth_token=otvet["access_token"])
        self.login = otvet["login"]
        self.accept()

    # Дожидается сетевого запроса перед закрытием, не обрывая поток Qt.
    def reject(self):
        if self.zadacha is not None:
            self.soobshchenie.setText("Дождитесь завершения запроса к серверу.")
            return
        super().reject()

    def closeEvent(self, event):
        if self.zadacha is not None:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)
