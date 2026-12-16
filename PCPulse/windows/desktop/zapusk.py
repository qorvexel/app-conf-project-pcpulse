import ctypes
from pathlib import Path
import subprocess
import sys
import traceback


# Сохраняет журнал сбоя и показывает пользователю сообщение Windows.
def pokazat_oshibku(root, oshibka):
    message = str(oshibka)
    path = root / "data" / "logs" / "startup.log"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(traceback.format_exc(), encoding="utf-8")
        message += "\n\nПодробности: " + str(path)
    except OSError:
        message += "\nНе удалось сохранить журнал в папку программы."
    print(message)
    ctypes.windll.user32.MessageBoxW(None, message, "PCPulse — ошибка запуска", 0x10)


# Запрашивает права администратора и открывает главное окно PCPulse.
def main():
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))
    if sys.platform != "win32":
        print("Этот запуск предназначен для Windows.")
        return 1
    if "--elevated" in sys.argv:
        try:
            if not ctypes.windll.shell32.IsUserAnAdmin():
                raise RuntimeError(
                    "Windows не предоставила права администратора. Попробуйте запуск из терминала администратора."
                )
            from pcmonitor.interfeis.glavnoe_okno import Prilozhenie
            sys.argv = [str(root / "PCMonitor.exe")]

            Prilozhenie().run()
            return 0
        except Exception as oshibka:
            pokazat_oshibku(root, oshibka)
            return 1
    arguments = subprocess.list2cmdline([str(root / "zapusk.py"), "--elevated"])

    launch = ctypes.windll.shell32.ShellExecuteW
    launch.argtypes = [
        ctypes.c_void_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_wchar_p,
        ctypes.c_int,
    ]
    launch.restype = ctypes.c_void_p
    rezultat = launch(None, "runas", sys.executable, arguments, str(root), 1)
    return 0 if rezultat and rezultat > 32 else 1



if __name__ == "__main__":
    raise SystemExit(main())
