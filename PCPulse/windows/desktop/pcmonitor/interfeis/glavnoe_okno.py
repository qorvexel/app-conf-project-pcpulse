from . import oformlenie as theme
from collections import deque
import os
from pathlib import Path
import queue
import sys
import threading
import time

from PySide6.QtCore import (
    Qt,
    QTimer,
    QFileInfo,
    QUrl,
)
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QLabel,
    QMessageBox,
    QFileIconProvider,
    QSystemTrayIcon,
)
from PySide6.QtGui import QDesktopServices

from ..server.svyaz_s_serverom import OshibkaAPI, Server
from ..nastroiki import Nastroiki, VERSION
from ..izmereniya.datchiki import chitat_oborudovanie, spisok_processov
from ..izmereniya.zamer import Zamer
from ..izmereniya.monitoring import Monitoring
from ..server.hranilishche import Hranilishche
from .elementy_okna import (
    znachok_menu,
    znachok_protsessa,
    znachok_programmy,
)

REDAKTIRUEMYE_POLYA = ("psu", "case", "budget")


from .ekrany import PUNKTY_MENU, sobrat_okno
from .kartochki import pokazat_istoriyu, pokazat_otchet


class Prilozhenie(QMainWindow):

    # Создаёт окно, загружает настройки и запускает мониторинг.
    def __init__(self):
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "PCPulse.Desktop"
            )
        self.qt = QApplication.instance() or QApplication(sys.argv)
        self.qt.setApplicationName("PCPulse")
        self.qt.setOrganizationName("PCPulse")
        self.qt.setStyle("Fusion")
        super().__init__()
        self.nastroiki = Nastroiki.load()
        theme.primenit_oformlenie(self.qt)
        self.hranilishche = Hranilishche(self.nastroiki)
        self.sobytia = queue.Queue()
        self.session = Zamer(self.nastroiki, self.hranilishche, self.sobytia)
        self.oborudovanie = None
        self.vybrannaya_igra = None
        self.igry = []
        self.processy = []
        self.stroki_istorii = []
        self.ryad_pokazanii = deque(maxlen=300)
        self.file_icons = QFileIconProvider()
        from .overlei import Overlei

        self.overlay = Overlei()
        self.idet_zamer = False
        self.poslednii_zamer = None
        self.f8_pressed = False
        self.setWindowTitle(f"PCPulse · {VERSION}")
        self.qt.setWindowIcon(znachok_programmy())
        self.setWindowIcon(znachok_programmy())
        self.resize(1320, 930)
        self.setMinimumSize(1040, 780)
        sobrat_okno(self)
        self.live_begun = time.monotonic()
        self.measurement_begun = None
        self.measurement_target = 0
        self.live = Monitoring(self.nastroiki, self.sobytia)
        self.live.start()
        self.tray = QSystemTrayIcon(znachok_programmy(), self)
        self.tray.setToolTip("PCPulse")
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.notice = QLabel()
        self.notice.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.notice.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.notice.setStyleSheet("background:#202024;color:#f2f2f3;border:1px solid #00b84a;"
            "border-radius:10px;padding:20px;font-size:14px;")
        self.notice_timer = QTimer(self)
        self.notice_timer.setSingleShot(True)
        self.notice_timer.timeout.connect(self.notice.hide)
        for screen in self.qt.screens():
            screen.geometryChanged.connect(self.obnovit_razreshenie)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.obrabotat_sobytiya)
        self.poll.start(200)
        self.zagruzit_nastroiki()
        threading.Thread(target=self.zagruzit_oborudovanie, daemon=True).start()


    def otkryt_uchetnuyu_zapis(self):
        from .uchetnaya_zapis import UchetnayaZapisOkno

        if not hasattr(self, "account_window"):
            self.account_window = UchetnayaZapisOkno(self)
        self.account_window.exec()

    # Сужает панель до значков или снова показывает подписи кнопок.
    def svernut_menu(self):
        self.menu_svernuto = not self.menu_svernuto
        if self.menu_svernuto:
            shirina = 72
            podpis = "Развернуть меню"
            vid = "expand"
        else:
            shirina = 224
            podpis = "Свернуть меню"
            vid = "collapse"

        self.bokovoe_menu.setFixedWidth(shirina)
        self.nazvanie_programmy.setVisible(not self.menu_svernuto)
        self.version_label.setVisible(not self.menu_svernuto)
        for knopka, (nazvanie, _) in zip(self.knopki_menu, PUNKTY_MENU):
            knopka.setText("" if self.menu_svernuto else nazvanie)
        self.knopka_menu.setIcon(znachok_menu(vid))
        self.knopka_menu.setText("" if self.menu_svernuto else podpis)
        self.knopka_menu.setToolTip(podpis)
        self.knopka_menu.setAccessibleName(podpis)

    # Открывает выбранную страницу.
    def otkryt_stranitsu(self, index):
        self.stranitsy.setCurrentIndex(index)
        if index == 3:
            self.obnovit_razreshenie()
        for i, b in enumerate(self.knopki_menu):
            b.setChecked(i == index)
        self.zagolovok.setText(PUNKTY_MENU[index][0])

    # Открывает список сохранённых сеансов.
    def otkryt_istoriyu(self):
        self.otkryt_stranitsu(2)

    # Записывает текущее разрешение экрана.
    def obnovit_razreshenie(self, *_):
        screen = self.screen() or self.qt.primaryScreen()
        if screen:
            size = screen.size()
            scale = screen.devicePixelRatio()
            self.polya["resolution"].setText(
                f"{round(size.width()*scale)}×{round(size.height()*scale)}"
            )
        else:
            self.polya["resolution"].clear()
            self.polya["resolution"].setPlaceholderText("Нет данных")

    # При показе окна проверяет текущий экран.
    def showEvent(self, event):
        super().showEvent(event)
        handle = self.windowHandle()
        if handle and not getattr(self, "_screen_connected", False):
            handle.screenChanged.connect(self.obnovit_razreshenie)
            self._screen_connected = True
        self.obnovit_razreshenie()

    # Открывает файл config.ini.
    def otkryt_nastroiki(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.nastroiki.config_file)))

    # Применяет обновлённые настройки подключения.
    def primenit_nastroiki(self):
        if self.session.zamer_idet:
            self.soobshchenie("Дождитесь окончания сеанса.")
            return False
        try:
            cfg = Nastroiki.load(self.nastroiki.config_file)
            if self.hranilishche.nesohranennye and (
                cfg.server_url != self.nastroiki.server_url
                or cfg.installation_id != self.nastroiki.installation_id
            ):
                self.soobshchenie("Сначала отправьте ожидающие отчёты на текущий сервер через обновление истории.")
                return False
            if not self.hranilishche.nesohranennye:
                self.hranilishche = Hranilishche(cfg)
                self.stroki_istorii = []
                pokazat_istoriyu(self)
            else:
                self.hranilishche.backend = Server(cfg)
            self.nastroiki = cfg
            self.live.config = cfg
            self.session = Zamer(cfg, self.hranilishche, self.sobytia)
            self.zagruzit_nastroiki()
            self.obnovit_istoriyu()
            self.status.setText("Настройки из config.ini применены.")
            return True
        except (ValueError, OSError):
            self.soobshchenie("Не удалось применить настройки.")
            return False

    # Запускает чтение конфигурации компьютера.
    def zagruzit_oborudovanie(self):
        try:
            hw = chitat_oborudovanie(self.nastroiki)
            self.sobytia.put(("hardware", hw))
            self.sobytia.put(("processes", spisok_processov()))
        except OSError:
            self.sobytia.put(("error", "Не удалось прочитать конфигурацию ПК."))

    # Перечитывает список запущенных программ.
    def obnovit_processy(self):
        self.knopka_obnovleniya.setEnabled(False)

        # Передаёт интерфейсу обновлённый список процессов.
        def fonovaya_zadacha():
            try:
                self.sobytia.put(("processes", spisok_processov()))
            except Exception:
                self.sobytia.put(("processes", []))

        threading.Thread(target=fonovaya_zadacha, daemon=True).start()

    # Запоминает выбранный процесс для мониторинга.
    def vybrat_process(self, index):
        if hasattr(self, "live"):
            self.live.pid = (
                self.processy[index]["pid"]
                if 0 <= index < len(self.processy)
                else None
            )

    # Сбрасывает прежние результаты поиска игры.
    def izmenit_nazvanie(self, *_):
        self.vybrannaya_igra = None
        self.igry = []
        self.spisok_igr.clear()
        self.spisok_igr.hide()

    # Ищет название игры через сервер.
    def naiti_igru(self):
        name = self.name_entry.text().strip()
        if not name:
            return self.soobshchenie("Введите название игры.")
        self.knopka_poisk.setEnabled(False)
        self.status.setText("Поиск игры в Steam…")

        nastroiki = self.nastroiki

        # Передаёт интерфейсу результаты поиска или ошибку сервера.
        def fonovaya_zadacha():
            try:
                games = Server(nastroiki).naiti_igry(name)
                self.sobytia.put(("games", games))
            except OshibkaAPI as exc:
                self.sobytia.put(("api_error", str(exc)))

        threading.Thread(target=fonovaya_zadacha, daemon=True).start()

    # Сохраняет выбранную игру.
    def vybrat_igru(self, index):
        self.vybrannaya_igra = self.igry[index] if 0 <= index < len(self.igry) else None

    # Передаёт введённые параметры ПК на сервер.
    def sohranit_nastroiki(self):
        fields = {key: self.polya[key].text() for key in REDAKTIRUEMYE_POLYA}
        hardware = self.oborudovanie
        self.zapros_v_fone("settings_saved", lambda hranilishche: hranilishche.sohranit_profil(fields, hardware))

    # Загружает сохранённые параметры установки.
    def zagruzit_nastroiki(self):
        if self.nastroiki.server_url:
            self.zapros_v_fone("profile", lambda hranilishche: hranilishche.profile())

    # Собирает параметры теста и запускает замер.
    def nachat_zamer(self):
        if not self.oborudovanie:
            return
        index = self.spisok_processov.currentIndex()
        proc = self.processy[index] if 0 <= index < len(self.processy) else None
        if not proc:
            return self.soobshchenie("Выберите процесс запущенной игры.")
        hw = dict(self.oborudovanie)
        self.obnovit_razreshenie()
        context = {
            "hardware": hw,
            "pid": proc["pid"],
            "process_exe": proc["exe"],
            "game_name": (
                self.vybrannaya_igra["name"]
                if self.vybrannaya_igra
                else (self.name_entry.text().strip() or proc["exe"])
            ),
            "steam_id": self.vybrannaya_igra["id"] if self.vybrannaya_igra else None,
            "use_gigachat": self.gigachat_check.isChecked(),
            "constraints": {
                k: self.polya[k].text().strip()
                for k in ["psu", "case", "resolution", "budget"]
            },
        }
        sekundy = self.duration_box.currentData()
        self.idet_zamer = True
        self.live.paused = True
        self.measurement_begun = None
        self.progress.setValue(0)
        self.obnovit_knopki(True)
        self.mode_pill.setText("СЕАНС ИДЁТ")
        self.session.start(context, sekundy)
        if self.overlay_check.isChecked():
            self.pokazat_overlei(True)

    # Меняет доступность кнопок на время теста.
    def obnovit_knopki(self, busy):
        for widget in [
            self.knopka_start,
            self.knopka_obnovleniya,
            self.knopka_poisk,
            self.spisok_processov,
            self.spisok_igr,
            self.duration_box,
            self.gigachat_check,
            self.name_entry,
        ]:
            widget.setEnabled(not busy)
        self.knopka_stop.setEnabled(busy)

    # Открывает поиск модели в браузере.
    def otkryt_magazin(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            self.qt.clipboard().setText(url)
            self.soobshchenie("Не удалось открыть браузер. Ссылка скопирована.")

    # Обновляет текущие значения и графики мониторинга.
    def pokazat_zamer(self, zamer):

        point = dict(zamer, elapsed_seconds=time.monotonic() - self.live_begun)
        self.ryad_pokazanii.append(point)
        tochki = list(self.ryad_pokazanii)
        for chart in (self.chart, self.temperature_chart):
            chart.zamery = tochki
            chart.update()
        for key, widget in self.metric_labels.items():
            znachenie = zamer.get(key)
            widget.setText(
                (f"{znachenie:.0f}" if key == "fps" else f"{znachenie:.0f}%")
                if isinstance(znachenie, (int, float))
                else "—"
            )
        self.poslednii_zamer = zamer
        self.overlay.obnovit_pokazaniya(zamer)
        if self.overlay.isVisible():
            self.peremestit_overlei()

    # Показывает уведомление об окончании сбора.
    def soobshit_o_zavershenii(self, stopped_early):
        nazvanie = "Замер остановлен" if stopped_early else "Тест завершён"
        self.pokazat_uvedomlenie(nazvanie, "Данные собраны. Готовим отчёт.")

    # Отображает короткое уведомление.
    def pokazat_uvedomlenie(self, nazvanie, text):
        if self.tray.isVisible() and QSystemTrayIcon.supportsMessages():
            self.tray.showMessage(nazvanie, text, QSystemTrayIcon.MessageIcon.Information, 7000)
        else:
            self.notice.setWordWrap(True)
            self.notice.setMaximumWidth(420)
            self.notice.setText(nazvanie + "\n" + text)
            self.notice.adjustSize()
            rect = self.screen().availableGeometry()
            self.notice.move(
                rect.right() - self.notice.width() - 24,
                rect.bottom() - self.notice.height() - 24,
            )
            self.notice.show()
            self.notice_timer.start(7000)

    # Обновляет таймер и полоску выполнения.
    def obnovit_taimer(self):
        if self.idet_zamer and self.measurement_begun is not None:
            proshlo = max(0, time.monotonic() - self.measurement_begun)
            remaining = self.overlay.ostalos_sekund()
            self.progress.setValue(
                min(100, int(proshlo / self.measurement_target * 100))
            )
            self.timer.setText(
                f"Осталось {remaining // 60:02}:{remaining % 60:02} · Сбор показателей"
            )

    # Обрабатывает события от фоновых потоков в главном окне.
    def obrabotat_sobytiya(self):
        try:
            while True:
                kind, data = self.sobytia.get_nowait()
                if kind == "hardware":
                    self.oborudovanie = data
                    for key in ["cpu", "gpu", "motherboard"]:
                        self.polya[key].setText(data.get(key) or "")
                        self.polya[key].setPlaceholderText("Нет данных")
                    ram = data.get("ram_gb")
                    speed = data.get("ram_speed_mhz")
                    self.polya["ram_gb"].setText(
                        f"{ram:g} ГиБ"
                        if isinstance(ram, (int, float)) and ram > 0
                        else ""
                    )
                    self.polya["ram_speed_mhz"].setText(
                        f"{speed:g} МГц"
                        if isinstance(speed, (int, float)) and speed > 0
                        else ""
                    )
                    self.obnovit_razreshenie()
                    self.knopka_start.setEnabled(True)
                    self.status.setText("Готово. Выберите игру и начните сеанс.")
                elif kind == "processes":
                    selected_pid = self.spisok_processov.currentData()
                    self.processy = sorted(data, key=lambda process: process["exe"].casefold())
                    self.spisok_processov.blockSignals(True)
                    self.spisok_processov.clear()
                    for proc in self.processy:
                        path = proc.get("path", "")
                        icon = (
                            self.file_icons.icon(QFileInfo(path))
                            if path and Path(path).is_file()
                            else znachok_protsessa()
                        )
                        if icon.isNull():
                            icon = znachok_protsessa()
                        nazvanie = proc["exe"] + (
                            (" · " + proc.get("title", "")[:40])
                            if proc.get("title")
                            else ""
                        )
                        self.spisok_processov.addItem(icon, nazvanie, proc["pid"])
                        self.spisok_processov.setItemData(
                            self.spisok_processov.count() - 1,
                            f"PID {proc['pid']}\n{path}",
                            Qt.ItemDataRole.ToolTipRole,
                        )
                    chosen = self.spisok_processov.findData(selected_pid)
                    self.spisok_processov.setCurrentIndex(chosen)
                    self.spisok_processov.blockSignals(False)
                    self.vybrat_process(chosen)
                    self.knopka_obnovleniya.setEnabled(True)
                elif kind == "games":
                    self.spisok_igr.blockSignals(True)
                    self.spisok_igr.clear()
                    self.igry = data
                    self.spisok_igr.setVisible(bool(data))
                    for g in data:
                        self.spisok_igr.addItem(
                            g["name"],
                            g["id"],
                        )
                    self.spisok_igr.setCurrentIndex(-1)
                    self.spisok_igr.blockSignals(False)
                    self.knopka_poisk.setEnabled(True)
                    self.status.setText(
                        "Выберите точную игру в списке." if data else "Игра не найдена."
                    )
                elif kind == "live_sample":
                    if not self.idet_zamer:
                        self.pokazat_zamer(data)
                elif kind == "collection_started":
                    self.measurement_begun, self.measurement_target = data
                    self.overlay.ustanovit_zamer(True, *data)
                    if self.overlay.isVisible():
                        self.peremestit_overlei()
                elif kind == "sample":
                    self.pokazat_zamer(data)
                elif kind == "collection_complete":
                    self.idet_zamer = False
                    self.live.paused = False
                    self.overlay.ustanovit_zamer(False, completed=True)
                    self.timer.setText(
                        "Замер остановлен. Готовим отчёт…"
                        if data
                        else "Замер завершён. Готовим отчёт…"
                    )
                    if not data:
                        self.progress.setValue(100)
                    self.knopka_stop.setEnabled(False)
                    self.soobshit_o_zavershenii(data)
                elif kind == "server_job":
                    self.pokazat_otvet(*data)
                elif kind == "report":
                    self.obnovit_istoriyu()
                    pokazat_otchet(self, data)
                    self.status.clear()
                    self.timer.setText("Замер завершён.")
                elif kind == "unsaved_report":
                    otchet, message = data
                    pokazat_otchet(self, otchet)
                    self.status.setText("Отчёт ожидает отправки. Чтобы повторить, обновите историю.")
                    self.timer.setText("Замер завершён · отчёт пока в памяти.")
                    self.soobshchenie(f"{message}\nОтчёт открыт. Обновите историю для повторной отправки.")
                elif kind == "status":
                    self.status.setText(data)
                    self.mode_pill.setText("ГОТОВИМ ОТЧЁТ")
                elif kind in ("error", "api_error"):
                    self.status.setText(data)
                    self.knopka_poisk.setEnabled(True)
                    self.soobshchenie(data)
                elif kind == "finished":
                    self.idet_zamer = False
                    self.live.paused = False
                    self.overlay.ustanovit_zamer(
                        False, completed=self.overlay.completed
                    )
                    self.obnovit_knopki(False)
                    self.mode_pill.setText("Готов к работе")
        except queue.Empty:
            pass
        self.obnovit_taimer()
        if os.name == "nt":
            import ctypes

            down = bool(ctypes.windll.user32.GetAsyncKeyState(0x77) & 0x8000)
            if down and not self.f8_pressed:
                self.overlay_check.setChecked(not self.overlay_check.isChecked())
            self.f8_pressed = down

    # Перемещает оверлей к окну игры.
    def peremestit_overlei(self):
        self.overlay.place(self.screen(), self.overlay_position.currentText().lower())

    # Показывает или скрывает оверлей.
    def pokazat_overlei(self, enabled):
        self.live.capture_frames = enabled
        if enabled:
            self.overlay.obnovit_pokazaniya(self.poslednii_zamer or {})
            self.overlay.show()
            self.peremestit_overlei()
        else:
            self.overlay.hide()

    # Выполняет запрос к серверу в фоне.
    def zapros_v_fone(self, name, operation):
        hranilishche = self.hranilishche

        # Возвращает результат запроса вместе с хранилищем, из которого он был отправлен.
        def fonovaya_zadacha():
            try:
                data = operation(hranilishche)
            except (OshibkaAPI, OSError, ValueError) as oshibka:
                self.sobytia.put(("server_job", (hranilishche, name, None, str(oshibka))))
            else:
                self.sobytia.put(("server_job", (hranilishche, name, data, None)))

        threading.Thread(target=fonovaya_zadacha, daemon=True).start()

    # Запрашивает список сеансов.
    def obnovit_istoriyu(self):
        self.history_status.setText("Загрузка истории…")
        self.history_refresh.setEnabled(False)

        self.zapros_v_fone("history", lambda hranilishche: hranilishche.history())

    # Загружает выбранный отчёт.
    def otkryt_otchet(self, index, _column=None):
        if 0 <= index < len(self.stroki_istorii):
            sid = self.stroki_istorii[index]["id"]
            self.zapros_v_fone("open_history", lambda hranilishche: hranilishche.otchet(sid))

    # Показывает результат фонового запроса.
    def pokazat_otvet(self, hranilishche, name, payload, oshibka):
        if hranilishche is not self.hranilishche:
            return
        if name == "history":
            self.history_refresh.setEnabled(True)
            if oshibka:
                self.history_status.setText(oshibka)
                return
            self.stroki_istorii, warning = payload
            pokazat_istoriyu(self)
            self.history_status.setText(warning or (
                f"Сеансов: {len(self.stroki_istorii)}"
                if self.stroki_istorii else "Сохранённых отчётов пока нет."
            ))
        elif oshibka:
            self.status.setText(oshibka)
            if name != "profile":
                self.soobshchenie(oshibka)
        elif name == "open_history":
            pokazat_otchet(self, payload)
        elif name == "profile":
            for key in REDAKTIRUEMYE_POLYA:
                if not self.polya[key].isModified():
                    self.polya[key].setText(payload.get(key, ""))
        elif name == "settings_saved":
            self.status.setText("Настройки сохранены на сервере.")

    # Открывает диалог с сообщением.
    def soobshchenie(self, text):
        QMessageBox.information(self, "PCPulse", text)

    # Проверяет состояние замера и закрывает окно.
    def closeEvent(self, event):
        if self.session.zamer_idet:
            self.soobshchenie("Завершите сеанс и дождитесь отчёта перед закрытием.")
            event.ignore()
        elif self.hranilishche.nesohranennye and QMessageBox.question(
            self, "Отчёт ожидает отправки",
            "Несохранённые отчёты в памяти будут потеряны после выхода. Выйти?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            event.ignore()
        else:
            self.poll.stop()
            self.live.close()
            self.overlay.close()
            self.notice_timer.stop()
            self.notice.close()
            self.tray.hide()
            event.accept()

    # Показывает окно и запускает обработку событий Qt.
    def run(self):
        self.show()
        self.qt.exec()

