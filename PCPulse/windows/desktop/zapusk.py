import ctypes
from pathlib import Path
import subprocess
import sys
import traceback


# Сохраняет журнал сбоя и показывает пользователю сообщение Windows.
def pokazat_oshibku(koren, oshibka):
    tekst = str(oshibka)
    put = koren / "data" / "logs" / "startup.log"
    try:
        put.parent.mkdir(parents=True, exist_ok=True)
        put.write_text(traceback.format_exc(), encoding="utf-8")
        tekst += "\n\nПодробности: " + str(put)
    except OSError:
        tekst += "\nНе удалось сохранить журнал в папку программы."
    print(tekst)
    ctypes.windll.user32.MessageBoxW(None, tekst, "PCPulse — ошибка запуска", 0x10)


# Показывает вход и регистрацию, после входа открывает мониторинг.
def otkryt_interfeis(koren):
    from PySide6.QtWidgets import QApplication, QDialog
    from pcmonitor.interfeis.glavnoe_okno import Prilozhenie
    from pcmonitor.interfeis.okno_vhoda import OknoVhoda
    from pcmonitor.interfeis.oformlenie import primenit_oformlenie
    from pcmonitor.nastroiki import Nastroiki
    from pcmonitor.server.avtorizatsiya import Avtorizatsiya
    from pcmonitor.server.svyaz_s_serverom import OshibkaAPI

    sys.argv = [str(koren / "zapusk.py")]
    qt = QApplication.instance() or QApplication(sys.argv)
    qt.setApplicationName("PCPulse")
    qt.setOrganizationName("PCPulse")
    qt.setStyle("Fusion")
    qt.setQuitOnLastWindowClosed(False)
    primenit_oformlenie(qt)
    while True:
        vhod = OknoVhoda(Nastroiki.load())
        if vhod.exec() != QDialog.DialogCode.Accepted:
            vhod.deleteLater()
            break
        try:
            okno = Prilozhenie(vhod.nastroiki, vhod.login)
            qt.setQuitOnLastWindowClosed(True)
            okno.run()
            smena = okno.smena_akkaunta
            okno.deleteLater()
        finally:
            qt.setQuitOnLastWindowClosed(False)
            try:
                Avtorizatsiya(vhod.nastroiki).vyiti()
            except OshibkaAPI:
                pass
            vhod.deleteLater()
        if not smena:
            break
    return 0


# Запускает программу через текущий Python; права нужны для сбора кадров Windows.
def main():
    koren = Path(__file__).resolve().parent
    sys.path.insert(0, str(koren))
    if sys.platform != "win32":
        print("PCPulse предназначен для Windows.")
        return 1
    if ctypes.windll.shell32.IsUserAnAdmin():
        try:
            return otkryt_interfeis(koren)
        except Exception as oshibka:
            pokazat_oshibku(koren, oshibka)
            return 1
    if "--elevated" in sys.argv:
        print("Windows не предоставила права администратора.")
        return 1
    argumenty = subprocess.list2cmdline([str(koren / "zapusk.py"), "--elevated"])
    zapusk = ctypes.windll.shell32.ShellExecuteW
    zapusk.argtypes = [
        ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
        ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int,
    ]
    zapusk.restype = ctypes.c_void_p
    rezultat = zapusk(None, "runas", sys.executable, argumenty, str(koren), 1)
    return 0 if rezultat and rezultat > 32 else 1


if __name__ == "__main__":
    raise SystemExit(main())
