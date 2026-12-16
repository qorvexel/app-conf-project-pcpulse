import math
from PySide6.QtCore import Qt, QSize, QPointF, QRectF
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
    QComboBox,
    QToolTip,
    QToolButton,
    QSizePolicy,
)
from ..nastroiki import ASSETS
from ..otchety.dannye_otcheta import znacheniya_grafika, format_vremeni, metki_vremeni, vremya_zamerov

MUTED = "#929298"
COLORS = {"cpu_percent": "#8bb5ff", "gpu_percent": "#00e65b", "ram_percent": "#c49eff"}

TABLE_STYLE = """
    QTableWidget { background:#19191c; color:#f2f2f3; border:1px solid #303036;
                   border-radius:8px; }
    QTableWidget::item { padding:0 12px; border-bottom:1px solid #303036; }
    QTableWidget::item:selected { background:#252529; color:#f2f2f3; }
    QHeaderView { background:transparent; }
    QHeaderView::section { background:#222226; color:#b7b7bf; padding:8px 12px;
                           border:0; border-bottom:1px solid #303036; font-weight:600; }
    QHeaderView::section:first, QHeaderView::section:only-one { border-top-left-radius:7px; }
    QHeaderView::section:last, QHeaderView::section:only-one { border-top-right-radius:7px; }
"""


# Создаёт текстовую подпись с параметрами оформления.
def nadpis(text, *, muted=False, size=None, bold=False):
    w = QLabel(text)
    if muted:
        w.setObjectName("muted")
    if size:
        font = QFont("Segoe UI", size)
        font.setBold(bold)
        w.setFont(font)
        w.setStyleSheet(f"font-size:{round(size * 1.33)}px;" + ("font-weight:650;" if bold else ""))
    w.setWordWrap(True)
    return w


# Создаёт рамку и контейнер карточки интерфейса.
def kartochka():
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    return frame, layout


# Создаёт кнопку и привязывает обработчик нажатия.
def knopka(text, callback, primary=False):
    b = QPushButton(text)
    b.clicked.connect(callback)
    if primary:
        b.setObjectName("primary")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


# Загружает запасной значок процесса из папки assets.
def znachok_protsessa():
    return QIcon(str(ASSETS / "assets/process.png"))


# Загружает значок программы для окна и панели задач.
def znachok_programmy():
    return QIcon(str(ASSETS / "assets/pcpulse.ico"))


# Загружает готовый значок кнопки или отчёта.
def znachok_menu(vid):
    return QIcon(str(ASSETS / f"assets/menu_{vid}.png"))


# Создаёт обычную кнопку Qt с готовым значком.
def knopka_menu(podpis, vid, deistvie):
    knopka = QPushButton(podpis)
    knopka.setObjectName("nav")
    knopka.setIcon(znachok_menu(vid))
    knopka.setIconSize(QSize(22, 22))
    knopka.setFixedHeight(44)
    knopka.setToolTip(podpis)
    knopka.setAccessibleName(podpis)
    knopka.clicked.connect(deistvie)
    return knopka


# Создаёт компактную кнопку со значком и подсказкой.
def knopka_so_znachkom(vid, podpis, deistvie):
    knopka = QToolButton()
    knopka.setIcon(znachok_menu(vid))
    knopka.setIconSize(QSize(18, 18))
    knopka.setFixedSize(36, 36)
    knopka.setAccessibleName(podpis)
    knopka.setToolTip(podpis)
    knopka.clicked.connect(deistvie)
    return knopka


class SpisokVybora(QComboBox):
    # Рисует стрелку раскрытия списка поверх стандартного оформления.
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(MUTED), 1.4))
        x, y = self.width() - 20, self.height() / 2
        painter.drawLine(QPointF(x - 4, y - 2), QPointF(x, y + 2))
        painter.drawLine(QPointF(x, y + 2), QPointF(x + 4, y - 2))

    # Пропускает прокрутку, чтобы колесо не меняло выбранный пункт.
    def wheelEvent(self, event):
        event.ignore()


SERIES_NAMES = {
    "cpu_percent": "CPU",
    "gpu_percent": "GPU",
    "ram_percent": "RAM",
    "fps": "FPS",
    "frame_time_ms": "Время кадра",
    "gpu_temp": "Температура GPU",
}


class MetkaGrafika(QWidget):
    # Создаёт цветную подпись одного ряда графика.
    def __init__(self, chart, key, color):
        super().__init__()
        self.chart, self.key = chart, key
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background:transparent;")
        stroka = QHBoxLayout(self)
        stroka.setContentsMargins(0, 2, 12, 2)
        stroka.setSpacing(7)
        square = QLabel()
        square.setFixedSize(9, 9)
        square.setStyleSheet("background:" + color + ";border:none;border-radius:2px;")
        self.name = nadpis(SERIES_NAMES.get(key, key), muted=True, size=8)
        self.color = color
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        stroka.setContentsMargins(8, 4, 8, 4)
        stroka.addWidget(square)
        stroka.addWidget(self.name)
        self.ustanovit_aktivnost(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(
            "Нажмите, чтобы закрепить линию. Повторный клик снимает закрепление."
        )

    # Подсвечивает ряд графика при наведении на подпись.
    def enterEvent(self, event):
        self.chart.podsvetit(self.key)

    # Снимает подсветку после ухода указателя.
    def leaveEvent(self, event):
        self.chart.podsvetit(None)

    # Закрепляет или снимает выделение ряда графика.
    def mousePressEvent(self, event):
        if event.knopka() == Qt.MouseButton.LeftButton:
            self.chart.zakrepit(self.key)

    # Обновляет оформление выбранной подписи ряда.
    def ustanovit_aktivnost(self, active):
        self.setStyleSheet("background:"
            + ("#29292f" if active else "transparent")
            + ";border:1px solid "
            + (self.color if active else "transparent")
            + ";border-radius:6px;")
        self.name.setStyleSheet("background:transparent;border:none;color:"
            + ("#f2f2f3" if active else MUTED)
            + ";font-size:11px;font-weight:"
            + ("650" if active else "400")
            + ";")


class Grafik(QWidget):
    # Готовит ряды, единицы измерения и обработку выделения графика.
    def __init__(self, series=None, percent=True, unit=None):
        super().__init__()
        self.zamery = []
        self.series = series or COLORS
        self.percent = percent
        self.setFixedHeight(280)
        self.unit = unit or ("%" if percent else " мс")
        self.duration_seconds = None
        self.setMouseTracking(True)
        self.hover_key = None
        self.hover_marker = None
        self.legend_chips = []
        self.pinned_key = None

    # Создаёт подписи рядов с возможностью закрепить выделение.
    def legenda(self):
        widget = QWidget()
        widget.setStyleSheet("background:transparent;")
        widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        stroka = QHBoxLayout(widget)
        stroka.setContentsMargins(35, 0, 0, 0)
        stroka.setSpacing(8)
        for key, color in self.series.items():
            chip = MetkaGrafika(self, key, color)
            stroka.addWidget(chip)
            self.legend_chips.append(chip)
        stroka.addStretch()
        widget.setToolTip("Нажмите на название, чтобы закрепить линию графика")
        return widget

    # Переключает закрепление выбранного ряда.
    def zakrepit(self, key):
        self.pinned_key = None if self.pinned_key == key else key
        self.ustanovit_vydelenie(self.pinned_key, force=True)

    # Передаёт выбранный ряд для временной подсветки.
    def podsvetit(self, key):
        self.ustanovit_vydelenie(key)

    # Обновляет подсветку ряда и его последней точки.
    def ustanovit_vydelenie(self, key, force=False):
        if self.pinned_key and not force:
            key = self.pinned_key
        if self.hover_key != key:
            self.hover_key = key
            self.hover_marker = None
            for chip in self.legend_chips:
                chip.ustanovit_aktivnost(chip.key == key)
            if key:
                _, lines = self.geometriya_grafika()
                tochki = [p for p in lines[key] if p]
                if tochki:
                    self.hover_marker = tochki[-1]
            self.update()

    # Возвращает точки текущего графика.
    @property
    def zamery(self):
        return self._zamery

    # Заменяет точки и сбрасывает рассчитанные координаты.
    @zamery.setter
    def zamery(self, values):
        self._zamery = values
        self._geometry_cache = None
        self._time_cache = None

    # Вычисляет координаты рядов и сохраняет их до изменения данных или размеров.
    def geometriya_grafika(self):
        cache_key = (
            self.width(),
            self.height(),
            self.percent,
            tuple(self.series.items()),
            self.duration_seconds,
        )
        if self._geometry_cache is not None and self._geometry_cache[0] == cache_key:
            return self._geometry_cache[1]
        left, top, bottom = 45, 12, self.height() - 52
        maximum, values = znacheniya_grafika(self.zamery, self.series, self.percent)
        times, start, end = self.diapazon_vremeni()
        xs = [left + (stamp - start) / (end - start) * (self.width() - left - 12) for stamp in times]
        lines = {
            key: [
                None if value is None else (
                    x, bottom - max(0, min(maximum, value)) / maximum * (bottom - top), value,
                )
                for x, value in zip(xs, series)
            ]
            for key, series in values.items()
        }
        rezultat = maximum, lines
        self._geometry_cache = cache_key, rezultat
        return rezultat

    # Определяет начало и конец шкалы времени.
    def diapazon_vremeni(self):
        dlitelnost = self.duration_seconds
        if self._time_cache is None or self._time_cache[0] != dlitelnost:
            times = vremya_zamerov(self.zamery)

            start = times[0] if times and dlitelnost is None else 0
            end = max(start + 1, max(times, default=0), dlitelnost or 0)
            self._time_cache = dlitelnost, (times, start, end)
        return self._time_cache[1]

    # Подбирает отметки для текущей ширины графика.
    def metki_osi(self):
        _, start, end = self.diapazon_vremeni()
        return metki_vremeni(start, end, max(120, self.width() - 57))

    # Переводит горизонтальную координату в секунды замера.
    def vremya_po_koordinate(self, x):
        _, start, end = self.diapazon_vremeni()
        return start + max(0, min(1, (x - 45) / max(1, self.width() - 57))) * (
            end - start
        )

    # Формирует текст подсказки для точки графика.
    def podskazka_znacheniya(self, key, value, x):
        return f"{format_vremeni(self.vremya_po_koordinate(x))} от начала · {SERIES_NAMES.get(key,key)}: {value:.1f}{self.unit}"

    # Ищет ближайшую точку к указателю.
    def naiti_tochku_grafika(self, x, y):
        _, lines = self.geometriya_grafika()
        best = (8, None, None)
        for key, tochki in lines.items():
            for a, b in zip(tochki, tochki[1:]):
                if a is None or b is None:
                    continue
                dx, dy = b[0] - a[0], b[1] - a[1]
                t = max(
                    0,
                    min(
                        1,
                        ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy or 1),
                    ),
                )
                distance = math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
                if distance < best[0]:
                    best = (distance, key, a[2] + t * (b[2] - a[2]))
        return best[1:]

    # Обновляет подсказку и маркер при перемещении мыши.
    def mouseMoveEvent(self, event):
        key = self.pinned_key or self.hover_key
        if key:
            _, lines = self.geometriya_grafika()
            tochki = lines[key]
            value = None
            x = event.position().x()
            for a, b in zip(tochki, tochki[1:]):
                if a and b and a[0] <= x <= b[0]:
                    fraction = (x - a[0]) / (b[0] - a[0] or 1)
                    value = a[2] + fraction * (b[2] - a[2])
                    break
        else:
            key, value = self.naiti_tochku_grafika(event.position().x(), event.position().y())
        self.podsvetit(key)
        if key and value is not None:
            maximum, _ = self.geometriya_grafika()
            x = max(45, min(self.width() - 12, event.position().x()))
            y = (
                self.height()
                - 52
                - max(0, min(maximum, value)) / maximum * (self.height() - 64)
            )
            self.hover_marker = (x, y, value)
            self.update()
            QToolTip.showText(
                event.globalPosition().toPoint(),
                self.podskazka_znacheniya(key, value, x),
                self,
            )
        else:
            QToolTip.hideText()

    # Убирает маркер при уходе указателя с графика.
    def leaveEvent(self, event):
        self.podsvetit(None)
        QToolTip.hideText()

    # Рисует сетку, оси, ряды показаний и выделенную точку.
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        left, top, bottom = 45, 12, h - 52
        maximum, lines = self.geometriya_grafika()
        p.setFont(QFont("Segoe UI", 8))
        for pct in [0, 25, 50, 75, 100]:
            y = bottom - pct / 100 * (bottom - top)
            p.setPen(QPen(QColor("#2b2b30"), 1))
            p.drawLine(QPointF(left, y), QPointF(w - 12, y))
            p.setPen(QColor(MUTED))
            p.drawText(0, int(y) + 4, str(round(pct / 100 * maximum)))
        _, start, end = self.diapazon_vremeni()
        for seconds, podpis in self.metki_osi():
            x = left + (seconds - start) / (end - start) * (w - left - 12)
            p.setPen(QPen(QColor("#25252a"), 1, Qt.PenStyle.DotLine))
            p.drawLine(QPointF(x, top), QPointF(x, bottom))
            p.setPen(QColor(MUTED))
            tw = p.fontMetrics().horizontalAdvance(podpis)
            p.drawText(int(max(0, min(w - tw, x - tw / 2))), int(bottom) + 20, podpis)
        p.drawText(
            self.rect().adjusted(0, h - 21, 0, 0),
            Qt.AlignmentFlag.AlignCenter,
            "Время от начала теста · мин:сек",
        )
        if not any(any(point for point in tochki) for tochki in lines.values()):
            p.setPen(QColor(MUTED))
            p.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter, "Нет измерений для графика"
            )
            return
        order = sorted(self.series, key=lambda key: key == self.hover_key)
        for key in order:
            color = self.series[key]
            path = QPainterPath()
            active = False
            for point in lines[key]:
                if point is None:
                    active = False
                    continue
                x, y, _ = point
                if active:
                    path.lineTo(x, y)
                else:
                    path.moveTo(x, y)
                    active = True
            stroke = QColor(color)
            if self.hover_key and key != self.hover_key:
                stroke.setAlpha(35)
            p.setPen(QPen(stroke, 3.2 if key == self.hover_key else 2.4))
            p.drawPath(path)
            tochki = [point for point in lines[key] if point]
            if len(tochki) == 1:
                p.setBrush(stroke)
                p.drawEllipse(QPointF(tochki[0][0], tochki[0][1]), 3, 3)
        if self.hover_key and self.hover_marker:
            x, y, value = self.hover_marker
            p.setPen(QPen(QColor("#708f7a"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x, top), QPointF(x, bottom))
            p.setBrush(QColor(self.series[self.hover_key]))
            p.setPen(QPen(QColor("#f2f2f3"), 2))
            p.drawEllipse(QPointF(x, y), 5, 5)
            p.setPen(QColor("#f2f2f3"))
            p.drawText(
                self.rect().adjusted(40, 0, -12, -self.height() + 22),
                Qt.AlignmentFlag.AlignRight,
                self.podskazka_znacheniya(self.hover_key, value, x),
            )
