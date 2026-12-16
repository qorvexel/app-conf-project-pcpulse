from PySide6.QtGui import QColor
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)
from ..otchety.dannye_otcheta import (
    glavnye_pokazateli,
    stroki_sravneniya,
    usloviya_zamera,
    polya_trebovanii,
    METRICS,
    kartochki_zamera,
    REVIEW_STYLES,
    chto_poprobovat,
)
import math


# Создаёт подпись для отчёта с заданным размером и цветом.
def text(value, size=13, muted=False, bold=False):
    nadpis = QLabel(str(value))
    nadpis.setWordWrap(True)
    nadpis.setStyleSheet(f'font-size:{size}px;color:{"#929298" if muted else "#f2f2f3"};background:transparent;font-weight:{"650" if bold else "400"};')
    return nadpis


# Создаёт контейнер для одного раздела отчёта.
def panel_otcheta(title):
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(10)
    layout.addWidget(text(title, 17, bold=True))
    return frame, layout


# Создаёт таблицу отчёта из заголовков и строк.
def table(headers, stroki):
    widget = QTableWidget(len(stroki), len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.verticalHeader().hide()
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    widget.setWordWrap(True)
    widget.setStyleSheet("QTableWidget{background:#19191c;border:0;gridline-color:#2c2c32;}QHeaderView::section{background:#222226;color:#b9b9c1;padding:8px;border:0;}")
    for i, stroka in enumerate(stroki):
        for j, value in enumerate(stroka):
            item = QTableWidgetItem(str(value))
            item.setToolTip(str(value))
            widget.setItem(i, j, item)
    widget.resizeRowsToContents()
    widget.setFixedHeight(
        min(
            700,
            widget.horizontalHeader().height()
            + sum(widget.rowHeight(i) for i in range(len(stroki)))
            + 6,
        )
    )
    return widget


class PanelOtcheta(QWidget):
    # Подготавливает область отчёта и запоминает класс графика.
    def __init__(self, chart_class):
        super().__init__()
        self.chart_class = chart_class
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(16)

    # Заполняет отчёт показателями, сравнением и графиками.
    def otobrazit(self, otchet):
        while self.layout.count():
            item = self.layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.setParent(None)
                widget.deleteLater()
        box = QWidget()
        stroka = QHBoxLayout(box)
        stroka.setContentsMargins(0, 0, 0, 0)
        stroka.setSpacing(12)
        for title, value, hint in glavnye_pokazateli(otchet):
            frame, col = panel_otcheta(title)
            v = text(value, 25)
            v.setStyleSheet("font-size:30px;font-weight:600;color:#f2f2f3;background:transparent;")
            v.setToolTip(hint)
            col.addWidget(v)
            stroka.addWidget(frame, 1)
        self.layout.addWidget(box)
        frame, col = panel_otcheta("Анализ по правилам")
        checks = QHBoxLayout()
        checks.setSpacing(12)
        for title, value, decision, state in kartochki_zamera(otchet):
            _, color, background = REVIEW_STYLES[state]
            check, details = panel_otcheta(title)
            check.setStyleSheet(f"QFrame#card{{border-left:3px solid {color};}}")
            details.addWidget(text(value, 25, bold=True))
            status = text(decision, 13, bold=True)
            status.setStyleSheet(f"color:{color};background:{background};padding:4px 8px;border-radius:6px;")
            details.addWidget(status, alignment=Qt.AlignmentFlag.AlignLeft)
            checks.addWidget(check, 1)
        col.addLayout(checks)
        if not kartochki_zamera(otchet):
            col.addWidget(text("Анализ пока недоступен", 12, muted=True))
        self.layout.addWidget(frame)
        steps = chto_poprobovat(otchet)
        if steps:
            frame, col = panel_otcheta("Что попробовать сначала")
            for step in steps:
                col.addWidget(text("• " + step, 12))
            self.layout.addWidget(frame)
        notes = usloviya_zamera(otchet)
        if notes:
            frame, col = panel_otcheta("Условия замера")
            for note in notes:
                col.addWidget(text("• " + note, 12))
            self.layout.addWidget(frame)
        graphs = QWidget()
        stroka = QVBoxLayout(graphs)
        stroka.setContentsMargins(0, 0, 0, 0)
        stroka.setSpacing(16)
        liniya_vremeni = otchet.get("timeline", [])

        # Добавляет график замера с выбранными рядами и единицей измерения.
        def graph(title, series, percent, unit, compact=False):
            frame, col = panel_otcheta(title)
            available = {
                k: v
                for k, v in series.items()
                if any(
                    isinstance(p.get(k), (int, float)) and math.isfinite(p[k])
                    for p in liniya_vremeni
                )
            }
            if not available:
                col.addWidget(
                    text("В этом сеансе нет измерений для графика.", 12, True)
                )
                return frame
            chart = self.chart_class(series=available, percent=percent, unit=unit)
            chart.duration_seconds = otchet.get("duration_seconds")
            chart.zamery = liniya_vremeni
            if compact:
                chart.setFixedHeight(220)
            col.addWidget(chart)
            col.addWidget(chart.legenda())
            if unit == " мс":
                col.addWidget(text("Время одного кадра. Меньше — плавнее.", 11, True))
            if unit == " FPS":
                col.addWidget(
                    text("Частота кадров за время теста. Выше — плавнее.", 11, True)
                )
            return frame

        stroka.addWidget(
            graph(
                "Нагрузка CPU / GPU / RAM, %",
                {
                    "cpu_percent": "#8bb5ff",
                    "gpu_percent": "#00e65b",
                    "ram_percent": "#c49eff",
                },
                True,
                "%",
            )
        )
        stroka.addWidget(
            graph(
                "Температура GPU, °C",
                {"gpu_temp": "#00e65b"},
                False,
                " °C",
            )
        )
        pair = QWidget()
        pair.setStyleSheet("background:transparent;")
        pair_row = QHBoxLayout(pair)
        pair_row.setContentsMargins(0, 0, 0, 0)
        pair_row.setSpacing(16)
        pair_row.addWidget(
            graph("FPS за время теста", {"fps": "#00e65b"}, False, " FPS", True), 1
        )
        pair_row.addWidget(
            graph("Время кадра, мс", {"frame_time_ms": "#c49eff"}, False, " мс", True),
            1,
        )
        stroka.addWidget(pair)
        self.layout.addWidget(graphs)
        if otchet["game"].get("recommended"):
            frame, col = panel_otcheta("Сравнение с рекомендуемыми требованиями")
            comparison = stroki_sravneniya(otchet)
            widget = table(
                ["Компонент", "Мой ПК", "Рекомендуется игре", "Соответствие"],
                [
                    (r["component"], r["installed"], r["required"], r["status"])
                    for r in comparison
                ],
            )
            widget.setIconSize(QSize(20, 20))
            colors = {"fail": "#ff9eac", "pass": "#75edaa", "unknown": "#929298"}
            for i, r in enumerate(comparison):
                for j in range(4):
                    widget.item(i, j).setToolTip(r["note"])
                widget.item(i, 3).setForeground(QColor(colors[r["severity"]]))
            col.addWidget(widget)
            if not polya_trebovanii(otchet["game"].get("recommended", "")):
                col.addWidget(
                    text(
                        otchet["game"].get("recommended")
                        or "Рекомендуемые требования недоступны.",
                        12,
                        True,
                    )
                )
            self.layout.addWidget(frame)
        frame, col = panel_otcheta("Измеренные показатели")
        stroki = [
            (name, str(s["mean"]), str(s["max"]))
            for key, name in METRICS.items()
            if (s := otchet["statistics"].get(key))
        ]
        col.addWidget(table(["Показатель", "Среднее", "Максимум"], stroki))
        self.layout.addWidget(frame)
