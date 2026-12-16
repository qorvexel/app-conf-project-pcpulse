from datetime import datetime

from PySide6.QtCore import (
    Qt,
    QSize,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QGridLayout,
    QTableWidgetItem,
)

from ..otchety.dannye_otcheta import (
    status_gigachat,
    itog_po_pravilam,
    podgotovit_otchet,
    nazvanie_zameny,
    kratkii_itog,
    otsenki_komplektuyushchih,
    gruppy_pokupok,
    REVIEW_STYLES,
    COMPONENT_NAMES,
)
from .elementy_okna import (
    nadpis,
    kartochka,
    knopka,
    znachok_menu,
)

# Заполняет список сеансов данными с сервера.
def pokazat_istoriyu(okno):
    okno.tablitsa_istorii.setRowCount(0)
    okno.tablitsa_istorii.setRowCount(len(okno.stroki_istorii))
    report_icon, open_icon = znachok_menu("report"), znachok_menu("open")
    for index, stroka in enumerate(okno.stroki_istorii):
        name = stroka["context"].get("game_name") or "Сеанс PCPulse"
        cell = QTableWidgetItem(report_icon, name)
        cell.setToolTip(name)
        okno.tablitsa_istorii.setItem(index, 0, cell)
        stamp = datetime.fromtimestamp(stroka["started"]).strftime("%d.%m.%Y %H:%M")
        okno.tablitsa_istorii.setItem(index, 1, QTableWidgetItem(stamp))
        action = knopka("Открыть", lambda checked=False, position=index: okno.otkryt_otchet(position))
        action.setIcon(open_icon)
        action.setIconSize(QSize(16, 16))
        action.setStyleSheet("""
            QPushButton { background: transparent; border: 1px solid transparent; padding: 7px 10px; }
            QPushButton:hover, QPushButton:focus { background:#242428; border-color:#303036; }
        """)
        okno.tablitsa_istorii.setCellWidget(index, 2, action)


# Убирает карточки предыдущего отчёта.
def ochistit_kartochki(okno):
    while okno.spisok_pokupok.count():
        item = okno.spisok_pokupok.takeAt(0)
        widget = item.widget()
        if widget:
            widget.setParent(None)
            widget.deleteLater()


# Заполняет экран результатами выбранного теста.
def pokazat_otchet(okno, otchet):
    otchet = podgotovit_otchet(otchet)
    ochistit_kartochki(okno)
    okno.pustoi_otchet.hide()
    okno.ramka_itoga.show()
    okno.products_widget.show()
    okno.panel_otcheta.otobrazit(otchet)
    okno.panel_otcheta.show()
    _, reshenie, color = itog_po_pravilam(otchet)
    okno.itog_testa.setText("●  " + reshenie)
    okno.itog_testa.setStyleSheet(f"color:{color};font-size:17px;font-weight:650;")
    okno.ramka_itoga.setStyleSheet(f"QFrame#card{{border-left:3px solid {color};}}")
    okno.preliminary_badge.setVisible(otchet["duration_seconds"] < 300)
    source = " · Тестовые данные" if otchet.get("sample_origin") == "synthetic" else ""
    okno.opisanie_testa.setText(
        f"{otchet['game']['name']} · {otchet['duration_seconds']/60:.1f} мин{source}"
    )
    ai = otchet.get("ai")
    show_ai = bool(ai or otchet["context"].get("use_gigachat"))
    if show_ai:
        okno.gigachat_badge.setText("●  GigaChat включён")
        color, background = "#75edaa", "#142c1d"
        status, detail = status_gigachat(otchet)
        okno.gigachat_badge.setToolTip(f"{status}\n{detail}".strip())
    else:
        okno.gigachat_badge.setText("○  GigaChat выключен")
        color, background = "#b6b6c0", "#2a2a30"
        okno.gigachat_badge.setToolTip("Анализ GigaChat был выключен для этого теста.")
    okno.gigachat_badge.setStyleSheet(f"color:{color};background:{background};padding:4px 8px;border-radius:6px;")
    for use_ai in ([False, True] if show_ai else [False]):
        reviews = otsenki_komplektuyushchih(otchet, ai=use_ai)
        if not reviews and not use_ai:
            continue
        frame, content = kartochka()
        nazvanie = "Оценка GigaChat" if use_ai else "Итог по конфигурации"
        content.addWidget(nadpis(nazvanie, size=17, bold=True))
        if use_ai:
            status, detail = status_gigachat(otchet)
            status_label = nadpis(status, muted=True)
            status_label.setToolTip(detail)
            content.addWidget(status_label)
            summary = (ai or {}).get("configuration_summary") or kratkii_itog(otchet)
            if summary:
                content.addWidget(nadpis(summary))
        setka = QGridLayout()
        setka.setSpacing(12)
        setka.setColumnStretch(0, 1)
        setka.setColumnStretch(1, 1)
        for index, review in enumerate(reviews):
            _, color, background = REVIEW_STYLES.get(review["verdict"], REVIEW_STYLES["no_data"])
            panel_otcheta, details = kartochka()
            panel_otcheta.setStyleSheet(f"QFrame#card{{border-left:3px solid {color};}}")
            details.addWidget(nadpis(review["component"], size=12, bold=True))
            reshenie = nadpis(review["status"], size=10, bold=True)
            # Метка занимает ширину полной фразы и остаётся в одну строку.
            reshenie.setWordWrap(False)
            reshenie.setStyleSheet(f"color:{color};background:{background};padding:4px 8px;border-radius:6px;")
            details.addWidget(reshenie, alignment=Qt.AlignmentFlag.AlignLeft)
            details.addWidget(nadpis(review["installed"], muted=True))
            details.addWidget(nadpis(review["reason"]))
            if review["candidate"]:
                details.addWidget(nadpis("Вариант: " + nazvanie_zameny(review, key="candidate")))
            details.addStretch()
            setka.addWidget(panel_otcheta, index // 2, index % 2, 1, 2 if len(reviews) == 1 else 1)
        content.addLayout(setka)
        okno.spisok_pokupok.addWidget(frame)
    pokazat_pokupki(okno, otchet)
    okno.otkryt_stranitsu(1)


# Показывает модели, проверки совместимости и ссылки.
def pokazat_pokupki(okno, otchet):
    groups = gruppy_pokupok(otchet)
    if not groups:
        return

    okno.spisok_pokupok.addWidget(nadpis("Что купить", size=17, bold=True))
    for category, zameny in groups:
        section, content = kartochka()
        content.addWidget(nadpis(COMPONENT_NAMES[category], size=12, bold=True))
        for upgrade in zameny:
            panel_otcheta, details = kartochka()
            panel_otcheta.setStyleSheet("QFrame#card{background:#202127;border-color:#393c48;}")
            heading = QHBoxLayout()
            heading.addWidget(nadpis(nazvanie_zameny(upgrade), size=14, bold=True), 1)
            if limit := upgrade.get("budget_limit_rub"):
                budget = f"Лимит {limit:,} ₽".replace(",", " ")
                heading.addWidget(nadpis(budget, muted=True))
            details.addLayout(heading)
            why = nadpis("Почему стоит рассмотреть замену", size=10, bold=True)
            details.addWidget(why)
            prichina = nadpis(upgrade["reason"])
            prichina.setTextFormat(Qt.TextFormat.PlainText)
            details.addWidget(prichina)
            details.addWidget(nadpis("Совместимость", size=10, bold=True))
            for check in upgrade["compatibility"]:
                passed = check["status"] == "pass"
                simvol = "✓" if passed else "!"
                color = "#75edaa" if passed else "#e7cb86"
                stroka = nadpis(f"{simvol}  {check['text']}")
                stroka.setTextFormat(Qt.TextFormat.PlainText)
                stroka.setStyleSheet(f"color:{color};")
                details.addWidget(stroka)
            links = QGridLayout()
            for index, item in enumerate(upgrade.get("shopping", {}).get("items", [])):
                action = knopka(item["title"].removesuffix(" — поиск") + " ↗",
                                lambda _checked=False, url=item["url"]: okno.otkryt_magazin(url))
                links.addWidget(action, index // 2, index % 2)
            details.addLayout(links)
            content.addWidget(panel_otcheta)
        okno.spisok_pokupok.addWidget(section)

