from PySide6.QtGui import QColor, QPalette


# Задаёт общую палитру и таблицу стилей приложения.
def primenit_oformlenie(app):
    palette = QPalette()
    for role, value in {
        QPalette.ColorRole.Window: "#101012",
        QPalette.ColorRole.WindowText: "#f2f2f3",
        QPalette.ColorRole.Base: "#19191c",
        QPalette.ColorRole.Text: "#f2f2f3",
        QPalette.ColorRole.Button: "#252529",
        QPalette.ColorRole.ButtonText: "#f2f2f3",
        QPalette.ColorRole.ToolTipBase: "#202024",
        QPalette.ColorRole.ToolTipText: "#f2f2f3",
        QPalette.ColorRole.Highlight: "#00e65b",
        QPalette.ColorRole.HighlightedText: "#121214",
    }.items():
        palette.setColor(role, QColor(value))
    app.setPalette(palette)
    app.setStyleSheet(BASE_STYLE)


BASE_STYLE = """
QWidget { background: #101012; color: #f2f2f3; font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }
QMainWindow, QWidget#base { background: #101012; }
QFrame#sidebar { background: #121214; border-right: 1px solid #242428; }
QLabel#znachokLogotipa { background: #192720; border: 1px solid #2f4739; border-radius: 10px; }
QLabel#nazvanieProgrammy { font-size: 19px; font-weight: 650; color: #f2f2f3; }
QFrame#parametryKompyutera QLineEdit { background:#202723; color:#f2f2f3; border:1px solid #467756; border-radius:8px; padding:10px 12px; }
QFrame#parametryKompyutera QLineEdit:focus { border-color:#00e65b; }
QFrame#parametryKompyutera QLineEdit[readOnly="true"] { background:#141416; color:#91919b; border:1px dashed #33333b; }
QFrame#parametryKompyutera QLineEdit[readOnly="true"]:focus { border-color:#666673; }
QFrame#card, QFrame#parametryKompyutera { background: #19191c; border: 1px solid #29292e; border-radius: 10px; }
QLabel { background: transparent; border: none; }
QTabWidget, QStackedWidget { background: transparent; }
QLabel#muted { color: #929298; }
QLabel#pill { color: #b8b8c0; background: #202024; border-radius: 10px; padding: 6px 12px; font-size: 11px; }
QLabel#title { font-size: 28px; font-weight: 600; }
QLabel#metric { font-size: 36px; font-weight: 600; }
QPushButton { background: #252529; border: 1px solid #393940; border-radius: 10px; padding: 11px 16px; font-weight: 600; }
QPushButton:hover { background: #303036; border-color: #62626b; }
QPushButton:disabled { color: #686870; background: #202024; border-color: #252529; }
QPushButton#primary { background: #efeff2; color: #121214; border: none; }
QPushButton#primary:hover { background: #ffffff; }
QPushButton#primary:disabled { background: #34343a; color: #72727c; }
QPushButton#nav { background: transparent; border: none; color: #909098; text-align: left; padding: 8px 10px; }
QToolButton { background: #19191c; border: 1px solid #303036; border-radius: 8px; }
QToolButton:hover { background: #242428; border-color: #62626b; }
QPushButton#nav:checked { background: #242428; color: #f2f2f3;  }
QPushButton#nav:!checked:hover { background: #202024; }
QLineEdit, QComboBox, QSpinBox { background: #141416; border: 1px solid #393940; border-radius: 10px; padding: 10px 12px; min-height: 22px; }
QLineEdit[readOnly="true"] { background: #17171a; color: #b9b9c1; border-color: #2e2e34; }
QLineEdit[readOnly="true"]:focus { border-color: #62626b; }
QLineEdit:focus, QComboBox:focus { border-color: #00e65b; }
QComboBox::drop-down { width: 30px; border: none; }
QComboBox QAbstractItemView { background: #202024; color: #f2f2f3; border: 1px solid #414148; selection-background-color: #36363c; padding: 8px; outline: 0; }
QComboBox QAbstractItemView::item { min-height: 38px; padding: 8px; }
QCheckBox { background: transparent; spacing: 9px; color: #c4c4ca; }
QCheckBox::indicator { width: 17px; height: 17px; border-radius: 5px; border: 1px solid #4a4a52; background: #151518; }
QCheckBox::indicator:checked { background: #00e65b; border-color: #00e65b; }
QProgressBar { background: #29292e; border: none; border-radius: 4px; min-height: 7px; max-height: 7px; }
QProgressBar::chunk { background: #00e65b; border-radius: 4px; }
QTextEdit { background: #19191c; border: 1px solid #303036; border-radius: 10px; padding: 16px; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 0; }
QScrollBar::handle:vertical { background: #424249; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QListWidget { background: #19191c; border: 1px solid #303036; border-radius: 10px; padding: 8px; }
QListWidget::item { padding: 14px; border-bottom: 1px solid #2c2c32; }
QListWidget::item:selected { background: #303037; border-radius: 8px; }
QMessageBox { background: #19191c; }
QToolTip { background: #25252b; color: white; padding: 8px; border: 1px solid #50505b; }
"""
