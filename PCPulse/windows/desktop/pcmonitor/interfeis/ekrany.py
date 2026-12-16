
from PySide6.QtCore import (
    Qt,
    QSize,
)
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QGridLayout,
    QLineEdit,
    QCheckBox,
    QStackedWidget,
    QScrollArea,
    QProgressBar,
    QAbstractItemView,
    QHeaderView,
    QTableWidget,
    QFormLayout,
    QTabWidget,
    QSizePolicy,
)

from ..nastroiki import VERSION
from .elementy_okna import (
    TABLE_STYLE,
    nadpis,
    kartochka,
    knopka,
    znachok_menu,
    znachok_programmy,
    knopka_menu,
    knopka_so_znachkom,
    SpisokVybora,
    Grafik,
)

# Названия и значки идут в том же порядке, что и страницы в sobrat_okno.
PUNKTY_MENU = (
    ("Обзор системы", "overview"),
    ("Отчёт и апгрейд", "report"),
    ("История сеансов", "history"),
    ("Настройки", "settings"),
)


# Создаёт боковую панель с логотипом, переходами и кнопкой сворачивания.
def sobrat_menu(okno):
    okno.bokovoe_menu = QFrame()
    okno.bokovoe_menu.setObjectName("sidebar")
    okno.bokovoe_menu.setFixedWidth(224)
    okno.menu_svernuto = False

    stolbets = QVBoxLayout(okno.bokovoe_menu)
    stolbets.setContentsMargins(14, 26, 14, 20)
    stolbets.setSpacing(8)
    shapka = QHBoxLayout()
    shapka.setContentsMargins(2, 0, 0, 0)
    shapka.setSpacing(10)
    znachok = QLabel()
    znachok.setObjectName("znachokLogotipa")
    znachok.setFixedSize(38, 38)
    znachok.setAlignment(Qt.AlignmentFlag.AlignCenter)
    znachok.setPixmap(znachok_programmy().pixmap(26, 26))
    shapka.addWidget(znachok)
    okno.nazvanie_programmy = QLabel("PCPulse")
    okno.nazvanie_programmy.setObjectName("nazvanieProgrammy")
    shapka.addWidget(okno.nazvanie_programmy, 1)
    stolbets.addLayout(shapka)
    stolbets.addSpacing(18)

    okno.knopki_menu = []
    for nomer, (podpis, vid) in enumerate(PUNKTY_MENU):
        # nomer закрепляет за кнопкой её страницу.
        knopka = knopka_menu(podpis, vid, lambda _checked, nomer=nomer: okno.otkryt_stranitsu(nomer))
        knopka.setCheckable(True)
        knopka.setChecked(nomer == 0)
        stolbets.addWidget(knopka)
        okno.knopki_menu.append(knopka)

    stolbets.addStretch()
    okno.podpis_akkaunta = QLabel("Аккаунт: " + okno.login)
    okno.podpis_akkaunta.setWordWrap(True)
    stolbets.addWidget(okno.podpis_akkaunta)
    from PySide6.QtWidgets import QPushButton
    okno.knopka_vyhoda = QPushButton("Выйти из аккаунта")
    okno.knopka_vyhoda.clicked.connect(okno.vyiti_iz_akkaunta)
    stolbets.addWidget(okno.knopka_vyhoda)
    okno.knopka_menu = knopka_menu("Свернуть меню", "collapse", okno.svernut_menu)
    stolbets.addWidget(okno.knopka_menu)
    okno.version_label = nadpis(f"v{VERSION}", muted=True, size=8)
    okno.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    stolbets.addWidget(okno.version_label)


# Собирает основное окно и добавляет четыре страницы.
def sobrat_okno(okno):
    osnova = QWidget()
    osnova.setObjectName("base")
    okno.setCentralWidget(osnova)
    razmetka = QHBoxLayout(osnova)
    razmetka.setContentsMargins(0, 0, 0, 0)
    razmetka.setSpacing(0)
    sobrat_menu(okno)
    razmetka.addWidget(okno.bokovoe_menu)
    okno.stranitsy = QStackedWidget()
    main = QWidget()
    main_layout = QVBoxLayout(main)
    main_layout.setContentsMargins(30, 28, 30, 16)
    main_layout.setSpacing(16)
    top = QHBoxLayout()
    okno.zagolovok = nadpis(PUNKTY_MENU[0][0])
    okno.zagolovok.setObjectName("title")
    top.addWidget(okno.zagolovok)
    top.addStretch()
    okno.mode_pill = nadpis("●  Готов к работе")
    okno.mode_pill.setWordWrap(False)
    okno.mode_pill.setObjectName("pill")
    top.addWidget(okno.mode_pill)
    main_layout.addLayout(top)
    main_layout.addWidget(okno.stranitsy, 1)
    okno.status = nadpis("Чтение конфигурации компьютера…", muted=True, size=8)
    main_layout.addWidget(okno.status)
    razmetka.addWidget(main, 1)
    ekran_monitoringa(okno)
    ekran_otcheta(okno)
    ekran_istorii(okno)
    ekran_nastroek(okno)


# Создаёт прокручиваемую область страницы.
def novaya_stranitsa(okno):
    content = QWidget()
    razmetka = QVBoxLayout(content)
    razmetka.setContentsMargins(0, 0, 0, 0)
    razmetka.setSpacing(16)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(content)
    okno.stranitsy.addWidget(scroll)
    return razmetka


# Собирает экран мониторинга и запуска замера.
def ekran_monitoringa(okno):
    razmetka = novaya_stranitsa(okno)
    stroka = QHBoxLayout()
    stroka.setSpacing(12)
    okno.metric_labels = {}
    for key, podpis, hint in [
        ("cpu_percent", "ПРОЦЕССОР", "Нагрузка CPU"),
        ("gpu_percent", "ВИДЕОКАРТА", "Нагрузка GPU"),
        ("ram_percent", "ПАМЯТЬ", "Использование RAM"),
    ]:
        frame, col = kartochka()
        col.addWidget(nadpis(podpis, muted=True, size=8))
        znachenie = nadpis("—")
        znachenie.setObjectName("metric")
        znachenie.setStyleSheet("color:#f2f2f3;font-size:36px;font-weight:600;")
        col.addWidget(znachenie)
        znachenie.setToolTip(hint)
        stroka.addWidget(frame, 1)
        okno.metric_labels[key] = znachenie
    razmetka.addLayout(stroka)
    workspace = QHBoxLayout()
    workspace.setSpacing(18)
    graph, graph_layout = kartochka()
    graph_layout.addWidget(nadpis("Пульс системы", size=12, bold=True))
    vkladki_grafikov = QTabWidget()
    vkladki_grafikov.setStyleSheet("QTabWidget::pane{border:0;background:transparent;}QTabBar::tab{padding:9px 16px;background:#252529;color:#929298;border-radius:6px;}QTabBar::tab:selected{background:#35353d;color:#f2f2f3;}")
    okno.chart = Grafik()
    okno.temperature_chart = Grafik(
        series={"gpu_temp": "#00e65b"},
        percent=False,
        unit=" °C",
    )
    for nazvanie, chart in [
        ("Нагрузка · %", okno.chart),
        ("Температура GPU · °C", okno.temperature_chart),
    ]:
        pane = QWidget()
        pane.setStyleSheet("background:transparent;")
        column = QVBoxLayout(pane)
        column.setContentsMargins(0, 8, 0, 0)
        column.addWidget(chart)
        column.addWidget(chart.legenda())
        vkladki_grafikov.addTab(pane, nazvanie)
    graph_layout.addWidget(vkladki_grafikov)
    graph.setFixedHeight(600)
    workspace.addWidget(graph, 3)
    frame, col = kartochka()
    frame.setFixedHeight(600)
    frame.setMinimumWidth(340)
    col.setSpacing(10)
    col.addWidget(nadpis("Новый сеанс", size=14, bold=True))
    setka = QGridLayout()
    setka.setHorizontalSpacing(12)
    setka.setVerticalSpacing(6)
    setka.addWidget(nadpis("Запущенное приложение", muted=True, size=8), 0, 0)
    okno.spisok_processov = SpisokVybora()
    okno.spisok_processov.setIconSize(QSize(26, 26))
    okno.spisok_processov.setMinimumHeight(48)
    okno.spisok_processov.currentIndexChanged.connect(okno.vybrat_process)
    setka.addWidget(okno.spisok_processov, 1, 0)
    okno.knopka_obnovleniya = knopka("↻", okno.obnovit_processy)
    okno.knopka_obnovleniya.setFixedWidth(42)
    okno.knopka_obnovleniya.setToolTip("Обновить процессы")
    setka.addWidget(okno.knopka_obnovleniya, 1, 1)
    setka.addWidget(nadpis("Название игры · необязательно", muted=True, size=8), 3, 0)
    okno.name_entry = QLineEdit()
    okno.name_entry.setPlaceholderText("Например, Cyberpunk 2077")
    okno.name_entry.textChanged.connect(okno.izmenit_nazvanie)
    setka.addWidget(okno.name_entry, 4, 0)
    okno.knopka_poisk = knopka("Найти", okno.naiti_igru)
    okno.knopka_poisk.setFixedWidth(76)
    setka.addWidget(okno.knopka_poisk, 4, 1)
    okno.spisok_igr = SpisokVybora()
    okno.spisok_igr.setPlaceholderText("Выберите точную игру и редакцию")
    okno.spisok_igr.currentIndexChanged.connect(okno.vybrat_igru)
    setka.addWidget(okno.spisok_igr, 6, 0, 1, 2)
    okno.spisok_igr.hide()
    setka.setColumnStretch(0, 1)
    col.addLayout(setka)
    okno.duration_box = SpisokVybora()
    for podpis, sekundy in (("1 минута", 60), ("5 минут", 300), ("10 минут", 600), ("15 минут", 900)):
        okno.duration_box.addItem(podpis, sekundy)
    okno.duration_box.setCurrentIndex(2)
    col.addWidget(okno.duration_box)
    okno.gigachat_check = QCheckBox("Объяснение GigaChat")
    okno.gigachat_check.setToolTip("Отправляет сводку замера на сервер PCPulse для пояснения GigaChat.")
    col.addWidget(okno.gigachat_check)
    col.addStretch(1)

    for combo in (okno.spisok_processov, okno.spisok_igr, okno.duration_box):
        combo.setMinimumWidth(0)
        combo.setMinimumContentsLength(8)
        combo.setSizeAdjustPolicy(
            SpisokVybora.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    okno.name_entry.setMinimumWidth(0)
    okno.name_entry.setSizePolicy(
        QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
    )
    okno.knopka_stop = knopka("Завершить", lambda: okno.session.stop())
    okno.knopka_stop.setEnabled(False)
    action_buttons = QHBoxLayout()
    action_buttons.addWidget(okno.knopka_stop)
    okno.knopka_start = knopka("Начать сеанс", okno.nachat_zamer, True)
    okno.knopka_start.setEnabled(False)
    action_buttons.addWidget(okno.knopka_start)
    col.addLayout(action_buttons)
    okno.overlay_check = QCheckBox("Оверлей поверх игры · F8")
    okno.overlay_check.toggled.connect(okno.pokazat_overlei)
    col.addWidget(okno.overlay_check)
    okno.overlay_position = SpisokVybora()
    okno.overlay_position.addItems(
        ["Сверху слева", "Сверху справа", "Снизу слева", "Снизу справа"]
    )
    okno.overlay_position.currentTextChanged.connect(
        lambda _: okno.peremestit_overlei()
    )
    col.addWidget(okno.overlay_position)
    okno.overlay_position.hide()
    okno.overlay_check.toggled.connect(okno.overlay_position.setVisible)
    okno.progress = QProgressBar()
    okno.progress.setTextVisible(False)
    col.addWidget(okno.progress)
    okno.timer = nadpis(
        "Отчёт появится после завершения сеанса.", muted=True, size=8
    )
    okno.timer.setFixedHeight(34)
    col.addWidget(okno.timer)
    workspace.addWidget(frame, 2)
    razmetka.addLayout(workspace)
    razmetka.addStretch()


# Создаёт верхний блок и область отчёта.
def ekran_otcheta(okno):
    razmetka = novaya_stranitsa(okno)
    okno.pustoi_otchet = QWidget()
    empty = QVBoxLayout(okno.pustoi_otchet)
    empty.setContentsMargins(16, 10, 16, 10)
    empty.setSpacing(12)
    empty.addStretch(2)
    okno.report_empty_icon = QLabel()
    okno.report_empty_icon.setFixedSize(64, 64)
    okno.report_empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    okno.report_empty_icon.setStyleSheet("background:#202024; border:1px solid #303036; border-radius:16px;")
    okno.report_empty_icon.setPixmap(znachok_menu("report").pixmap(30, 30))
    empty.addWidget(okno.report_empty_icon, alignment=Qt.AlignmentFlag.AlignHCenter)
    empty_title = nadpis("Отчёт не открыт", bold=True, size=18)
    empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
    empty.addWidget(empty_title)
    empty.addWidget(knopka("Открыть историю сеансов", okno.otkryt_istoriyu),
                    alignment=Qt.AlignmentFlag.AlignHCenter)
    empty.addStretch(3)
    razmetka.addWidget(okno.pustoi_otchet, 1)
    okno.ramka_itoga, summary = kartochka()
    okno.ramka_itoga.hide()
    heading = QHBoxLayout()
    heading.addWidget(nadpis("Результаты теста", size=16, bold=True))
    okno.gigachat_badge = nadpis("", size=9, bold=True)
    okno.gigachat_badge.setWordWrap(False)
    heading.addWidget(okno.gigachat_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
    okno.preliminary_badge = nadpis("Предварительный результат", size=9, bold=True)
    okno.preliminary_badge.setWordWrap(False)
    okno.preliminary_badge.setToolTip("Тест длился меньше пяти минут.")
    okno.preliminary_badge.setStyleSheet("color:#e7cb86;background:#373321;padding:4px 8px;border-radius:6px;")
    heading.addWidget(okno.preliminary_badge, alignment=Qt.AlignmentFlag.AlignVCenter)
    heading.addStretch()
    summary.addLayout(heading)
    okno.itog_testa = nadpis("", size=13, bold=True)
    summary.addWidget(okno.itog_testa)
    okno.opisanie_testa = nadpis("", muted=True)
    summary.addWidget(okno.opisanie_testa)
    razmetka.addWidget(okno.ramka_itoga)
    from .vid_otcheta import PanelOtcheta

    okno.panel_otcheta = PanelOtcheta(Grafik)
    okno.panel_otcheta.hide()
    razmetka.addWidget(okno.panel_otcheta)
    okno.products_widget = QWidget()
    okno.products_widget.hide()
    okno.spisok_pokupok = QVBoxLayout(okno.products_widget)
    okno.spisok_pokupok.setContentsMargins(0, 0, 0, 0)
    okno.spisok_pokupok.setSpacing(12)
    razmetka.addWidget(okno.products_widget)


# Создаёт список истории и кнопку обновления.
def ekran_istorii(okno):
    razmetka = novaya_stranitsa(okno)
    toolbar = QHBoxLayout()
    okno.history_status = nadpis("История хранится на сервере.", muted=True)
    toolbar.addWidget(okno.history_status, alignment=Qt.AlignmentFlag.AlignVCenter)
    toolbar.addStretch()
    okno.history_refresh = knopka_so_znachkom("refresh", "Обновить историю", okno.obnovit_istoriyu)
    toolbar.addWidget(okno.history_refresh, alignment=Qt.AlignmentFlag.AlignVCenter)
    razmetka.addLayout(toolbar)
    okno.tablitsa_istorii = QTableWidget(0, 3)
    okno.tablitsa_istorii.setHorizontalHeaderLabels(["Сеанс", "Дата и время", "Отчёт"])
    okno.tablitsa_istorii.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    okno.tablitsa_istorii.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    okno.tablitsa_istorii.setShowGrid(False)
    okno.tablitsa_istorii.setIconSize(QSize(23, 23))
    okno.tablitsa_istorii.verticalHeader().hide()
    okno.tablitsa_istorii.verticalHeader().setDefaultSectionSize(56)
    header = okno.tablitsa_istorii.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
    okno.tablitsa_istorii.setColumnWidth(1, 174)
    okno.tablitsa_istorii.setColumnWidth(2, 128)
    okno.tablitsa_istorii.cellDoubleClicked.connect(okno.otkryt_otchet)
    header.setHighlightSections(False)
    okno.tablitsa_istorii.setStyleSheet(TABLE_STYLE)
    razmetka.addWidget(okno.tablitsa_istorii, 1)
    okno.obnovit_istoriyu()


# Собирает экран параметров ПК и информации об аккаунте.
def ekran_nastroek(okno):
    razmetka = novaya_stranitsa(okno)
    okno.polya = {}
    settings_row = QHBoxLayout()
    settings_row.setSpacing(18)
    frame, col = kartochka()
    frame.setObjectName("parametryKompyutera")
    col.addWidget(nadpis("Ваш компьютер", size=12, bold=True))
    form = QFormLayout()
    form.setSpacing(10)
    for key, podpis in [
        ("cpu", "Процессор"),
        ("gpu", "Игровая видеокарта"),
        ("motherboard", "Материнская плата"),
    ]:
        field = QLineEdit()
        field.setReadOnly(True)
        field.setPlaceholderText("Чтение конфигурации…")
        okno.polya[key] = field
        form.addRow(podpis, field)
    memory = QWidget()
    memory.setObjectName("memoryFields")
    memory.setStyleSheet("QWidget#memoryFields { background: transparent; }")
    memory_row = QHBoxLayout(memory)
    memory_row.setContentsMargins(0, 0, 0, 0)
    memory_row.setSpacing(10)
    for key, podpis in [
        ("ram_gb", "Объём оперативной памяти"),
        ("ram_speed_mhz", "Скорость оперативной памяти"),
    ]:
        field = QLineEdit()
        field.setReadOnly(True)
        field.setPlaceholderText("Нет данных")
        field.setAccessibleName(podpis)
        field.setMinimumWidth(0)
        okno.polya[key] = field
        memory_row.addWidget(field, 1)
    form.addRow("Оперативная память", memory)
    resolution = QLineEdit()
    okno.polya["resolution"] = resolution
    form.addRow("Разрешение экрана", resolution)
    form.addRow(nadpis("Заполните вручную", size=10, bold=True))
    okno.polya["resolution"].setReadOnly(True)
    for klyuch, podpis, primer in (
        ("psu", "Блок питания", "Например, модель и мощность БП"),
        ("case", "Корпус", "Модель корпуса"),
        ("budget", "Бюджет апгрейда, ₽", "Например, 100000"),
    ):
        pole = QLineEdit()
        pole.setPlaceholderText(primer)
        okno.polya[klyuch] = pole
        form.addRow(podpis, pole)
    okno.obnovit_razreshenie()
    col.addLayout(form)
    col.addWidget(
        knopka("Сохранить конфигурацию", okno.sohranit_nastroiki),
        alignment=Qt.AlignmentFlag.AlignLeft,
    )
    settings_row.addWidget(frame, 3, Qt.AlignmentFlag.AlignTop)
    api, col = kartochka()
    col.addWidget(nadpis("Аккаунт", size=12, bold=True))
    col.addWidget(nadpis(okno.login))
    opisanie = nadpis("Подключение к серверу настроено автоматически. Отчёты и параметры ПК сохраняются в вашем аккаунте.", muted=True)
    opisanie.setWordWrap(True)
    col.addWidget(opisanie)
    settings_row.addWidget(api, 2, Qt.AlignmentFlag.AlignTop)
    razmetka.addLayout(settings_row)
    razmetka.addStretch()
