"""Окно входа и личных отчетов. Сетевые запросы выполняются в фоне."""

import math
import queue
import threading
from datetime import datetime

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox,
    QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ..server.svyaz_s_serverom import OshibkaAPI
from ..server.uchetnaya_zapis import NuzhenVhod, UchetnayaZapis


class UchetnayaZapisOkno(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("PCPulse · Учетная запись")
        self.resize(820, 650)
        self.api = None
        self.busy = False
        self.offset = 0
        self.total = 0
        self.report_id = None
        self.events = queue.Queue()
        layout = QVBoxLayout(self)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        self._login_page()
        self._reports_page()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._receive)
        self.timer.start(100)

    def _button(self, text, callback, layout):
        button = QPushButton(text)
        button.clicked.connect(callback)
        layout.addWidget(button)
        return button

    def _login_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Вход в PCPulse"))
        form = QFormLayout()
        self.address = QLineEdit("https://48-102-160-127.sslip.io")
        self.address.setAccessibleName("Адрес API учетных записей")
        self.username = QLineEdit()
        self.username.setMaxLength(32)
        self.username.setPlaceholderText("Латинские буквы, цифры и _")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setMaxLength(128)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm.setMaxLength(128)
        form.addRow("Сервер", self.address)
        form.addRow("Имя пользователя", self.username)
        form.addRow("Пароль (10–128 символов)", self.password)
        form.addRow("Повтор пароля (при регистрации)", self.confirm)
        layout.addLayout(form)
        self.register = QCheckBox("Создать новую учетную запись")
        self.confirm.setEnabled(False)
        self.register.toggled.connect(self.confirm.setEnabled)
        layout.addWidget(self.register)
        self._button("Продолжить", self._login, layout)
        self.password.returnPressed.connect(self._login)
        layout.addWidget(QLabel("Пароль и токен не сохраняются в файлы. После перезапуска войдите снова."))
        layout.addStretch()
        self.pages.addWidget(page)

    def _reports_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        top = QHBoxLayout()
        self.account_label = QLabel()
        self.account_label.setTextFormat(Qt.TextFormat.PlainText)
        top.addWidget(self.account_label, 1)
        self._button("Выйти", self._logout, top)
        layout.addLayout(top)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Название", "CPU %", "GPU %", "RAM %", "FPS"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._open_selected)
        layout.addWidget(self.table)
        toolbar = QHBoxLayout()
        self.previous = self._button("Назад", lambda: self._load(self.offset - 20), toolbar)
        self.page_label = QLabel()
        toolbar.addWidget(self.page_label)
        self.next = self._button("Далее", lambda: self._load(self.offset + 20), toolbar)
        self._button("Обновить", lambda: self._load(self.offset), toolbar)
        layout.addLayout(toolbar)
        form = QFormLayout()
        self.title = QLineEdit()
        self.title.setMaxLength(200)
        form.addRow("Название отчета", self.title)
        self.fields = {}
        for key, label, maximum in (
            ("cpu_percent", "CPU, %", 100), ("gpu_percent", "GPU, %", 100),
            ("ram_percent", "RAM, %", 100), ("fps", "FPS (-1: нет данных)", 10000),
            ("duration_seconds", "Длительность, с", 604800),
        ):
            field = QSpinBox()
            field.setRange(-1 if key == "fps" else 0, maximum)
            self.fields[key] = field
            form.addRow(label, field)
        layout.addLayout(form)
        buttons = QHBoxLayout()
        self._button("Новый", self._new, buttons)
        self._button("Текущие показатели ПК", self._sample, buttons)
        self._button("Сохранить", self._save, buttons)
        self._button("Удалить", self._delete, buttons)
        layout.addLayout(buttons)
        self.pages.addWidget(page)
        self._new()

    def _run(self, operation, success):
        if self.busy:
            return
        self.busy = True
        self.pages.setEnabled(False)
        self.message.setText("Подключение к серверу…")

        def worker():
            try:
                result = operation()
                error = None
            except (OshibkaAPI, OSError, ValueError) as exc:
                result, error = None, exc
            except Exception:
                result, error = None, OshibkaAPI("Не удалось обработать ответ сервера.")
            self.events.put((result, error, success))

        threading.Thread(target=worker, daemon=True).start()

    def _receive(self):
        try:
            result, error, success = self.events.get_nowait()
        except queue.Empty:
            return
        self.busy = False
        self.pages.setEnabled(True)
        if error is not None:
            if isinstance(error, NuzhenVhod) or (self.api and self.api.user is None):
                self._forget_reports()
                self.pages.setCurrentIndex(0)
            self.message.setText(str(error))
        else:
            self.message.clear()
            success(result)

    def _login(self):
        if self.busy:
            return
        password = self.password.text()
        registering = self.register.isChecked()
        if registering and password != self.confirm.text():
            self.message.setText("Пароли не совпадают.")
            return
        try:
            api = UchetnayaZapis(self.address.text())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        username = self.username.text().strip()
        self.password.clear()
        self.confirm.clear()
        self.api = api

        def ready(user):
            self.account_label.setText("Пользователь: " + user["username"])
            self.pages.setCurrentIndex(1)
            self._new()
            self._load(0)

        self._run(lambda: api.voiti(username, password, register=registering), ready)

    def _logout(self):
        def ready(_):
            self._forget_reports()
            self.pages.setCurrentIndex(0)
            self.message.setText("Вы вышли из учетной записи.")
        self._run(self.api.vyiti, ready)

    def _forget_reports(self):
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self.table.blockSignals(False)
        self.account_label.clear()
        self.offset = self.total = 0
        self._new()

    def _load(self, offset):
        offset = max(0, offset)

        def ready(page):
            self.offset, self.total = offset, page["total"]
            if self.total and offset >= self.total:
                self._load(((self.total - 1) // 20) * 20)
                return
            self.table.blockSignals(True)
            self.table.setRowCount(len(page["items"]))
            for row, report in enumerate(page["items"]):
                for column, key in enumerate(("title", "cpu_percent", "gpu_percent", "ram_percent", "fps")):
                    value = report[key]
                    item = QTableWidgetItem(str(value) if value is not None else "Нет данных")
                    item.setData(Qt.ItemDataRole.UserRole, report["id"])
                    self.table.setItem(row, column, item)
            self.table.clearSelection()
            self.table.blockSignals(False)
            self._new()
            self.previous.setEnabled(offset > 0)
            self.next.setEnabled(offset + 20 < self.total)
            self.page_label.setText(f"Страница {offset // 20 + 1} · Отчетов: {self.total}")

        self._run(lambda: self.api.spisok(offset), ready)

    def _new(self):
        self.report_id = None
        self.title.setText("Замер " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        for key, field in self.fields.items():
            field.setValue(-1 if key == "fps" else 0)
        self.table.clearSelection()

    def _open_selected(self):
        if self.busy or self.table.currentRow() < 0 or not self.table.selectedItems():
            return
        report_id = self.table.item(self.table.currentRow(), 0).data(Qt.ItemDataRole.UserRole)

        def ready(report):
            self.report_id = report["id"]
            self.title.setText(report["title"])
            for key, field in self.fields.items():
                field.setValue(-1 if report[key] is None else report[key])

        self._run(lambda: self.api.prochitat(report_id), ready)

    def _sample(self):
        sample = self.parent().poslednii_zamer or {}
        if any(not isinstance(sample.get(key), (int, float)) or not math.isfinite(sample[key])
               for key in ("cpu_percent", "gpu_percent", "ram_percent")):
            self.message.setText("Не все датчики доступны. Заполните значения вручную или дождитесь показателей.")
            return
        self._new()
        for key in ("cpu_percent", "gpu_percent", "ram_percent", "fps"):
            value = sample.get(key)
            if isinstance(value, (int, float)) and math.isfinite(value):
                self.fields[key].setValue(round(value))
        self.message.setText("Текущие показатели заполнены. Нажмите «Сохранить» для отправки.")

    def _save(self):
        title = self.title.text().strip()
        if not title:
            self.message.setText("Укажите название отчета.")
            return
        payload = {key: field.value() for key, field in self.fields.items()}
        payload.update(title=title, fps=None if payload["fps"] == -1 else payload["fps"])
        report_id = self.report_id
        self._run(lambda: self.api.sohranit(payload, report_id), lambda _: self._load(self.offset))

    def _delete(self):
        report_id = self.report_id
        if report_id is None:
            self.message.setText("Выберите отчет в списке.")
            return
        answer = QMessageBox.question(self, "Удаление отчета", "Удалить выбранный отчет с сервера?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                     QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self._run(lambda: self.api.udalit(report_id), lambda _: self._load(self.offset))

    def done(self, result):
        if not self.busy:
            super().done(result)

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            super().closeEvent(event)
