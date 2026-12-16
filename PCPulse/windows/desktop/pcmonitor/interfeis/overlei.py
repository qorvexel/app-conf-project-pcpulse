from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
import math
import time


class Overlei(QWidget):
    # Создаёт оверлей, который остаётся поверх игры и пропускает нажатия мыши.
    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setObjectName("overlay")
        self.setStyleSheet("QWidget#overlay{background:transparent;}")
        self.setFixedWidth(300)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.text = QLabel()
        self.text.setTextFormat(Qt.TextFormat.RichText)
        self.text.setStyleSheet(
            "background:rgba(20,20,23,235);color:#f2f2f3;"
            "border:1px solid #3c3c44;border-radius:12px;padding:14px;"
            'font-family:Consolas,"Segoe UI";font-size:13px;'
        )
        layout.addWidget(self.text)
        self.active = False
        self.completed = False
        self.deadline = None
        self.sample = {}
        self.clock = QTimer(self)
        self.clock.setInterval(250)
        self.clock.timeout.connect(self.otobrazit)
        self.otobrazit()

    # Форматирует показание для оверлея и выводит прочерк при отсутствии данных.
    @staticmethod
    def value(zamer, key, suffix, decimals=0):
        value = zamer.get(key)
        return (
            f"{value:.{decimals}f}{suffix}" if isinstance(value, (int, float)) else "—"
        )

    # Обновляет состояние замера и запускает или останавливает таймер оверлея.
    def ustanovit_zamer(self, active, begun=None, seconds=0, completed=False):
        self.active, self.completed = active, completed
        self.deadline = begun + seconds if active and begun is not None else None
        if active:
            self.clock.start()
        else:
            self.clock.stop()
        self.otobrazit()

    # Округляет оставшееся время замера вверх до целой секунды.
    def ostalos_sekund(self):
        return (
            max(0, math.ceil(self.deadline - time.monotonic()))
            if self.deadline is not None
            else 0
        )

    # Заменяет показания оверлея последним полученным замером.
    def obnovit_pokazaniya(self, zamer):
        self.sample = zamer
        self.otobrazit()

    # Выводит статус замера, FPS и нагрузку компонентов.
    def otobrazit(self):
        zamer, v = self.sample, self.value
        color = (
            ("#00e65b" if int(time.monotonic() * 2) % 2 else "#246b40")
            if self.active
            else "#777780"
        )
        if self.active:
            seconds = self.ostalos_sekund()
            status = (
                f"Осталось {seconds // 60:02}:{seconds % 60:02}"
                if self.deadline is not None
                else "Подготовка замера…"
            )
        else:
            status = "Замер завершён" if self.completed else "Прямой эфир"
        stroki = [f'<b>PCPulse</b> <span style="color:{color}">●</span>', status]
        stroki.extend(
            [
                f"FPS   {v(zamer,'fps','',1)}    Кадр {v(zamer,'frame_time_ms',' мс',1)}",
                f"CPU   {v(zamer,'cpu_percent','%')}",
                f"GPU   {v(zamer,'gpu_percent','%')}    {v(zamer,'gpu_temp',' °C')}",
                f"RAM   {v(zamer,'ram_percent','%')}    {v(zamer,'ram_used_gb',' ГиБ',1)}",
            ]
        )
        self.text.setText("<br>".join(stroka.replace("  ", "&nbsp; ") for stroka in stroki))
        self.adjustSize()

    # Останавливает таймер при закрытии оверлея.
    def closeEvent(self, event):
        self.clock.stop()
        super().closeEvent(event)

    # Помещает оверлей в выбранный угол рабочей области экрана.
    def place(self, screen, position):
        rect = screen.availableGeometry()
        margin = 22
        right = "справа" in position
        bottom = "снизу" in position
        x = rect.right() - self.width() - margin if right else rect.left() + margin
        y = rect.bottom() - self.height() - margin if bottom else rect.top() + margin
        self.move(x, y)
