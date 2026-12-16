import json
import math
import os
from pathlib import Path
import platform
import re
import subprocess
import time

import psutil

from .kadry_windows import SborKadrov
from .videokarta_windows import PokazateliGPU, adapters

GB = 1024**3


# Запускает системную команду и возвращает её текст.
def command(args, timeout=8):
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=True,
        creationflags=0x08000000 if os.name == "nt" else 0,
    ).stdout.strip()


# Выполняет встроенную команду Windows с выводом в UTF-8.
def powershell(script):
    return command(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " + script,
        ],
        15,
    )


# Приводит ответ с одним или несколькими элементами к списку.
def v_spisok(value):
    return value if isinstance(value, list) else ([value] if value else [])


# Читает число из значения Windows.
def chislo(value):
    if value is None:
        return None
    match = re.search(r"-?\d+(?:[.,]\d+)?", str(value).replace("\u00a0", ""))
    try:
        n = float(match.group().replace(",", ".")) if match else None
        return n if n is not None and math.isfinite(n) else None
    except ValueError:
        return None


class PokazateliSistemy:
    # Первый вызов задаёт начальную точку для расчёта загрузки CPU.
    def __init__(self):
        psutil.cpu_percent()
        self.schetchik_processa = None

    # Читает общую загрузку процессора и оперативной памяти.
    def system(self):
        memory = psutil.virtual_memory()
        return {
            "cpu_percent": psutil.cpu_percent(),
            "ram_percent": memory.percent,
            "ram_total_gb": memory.total / GB,
            "ram_used_gb": (memory.total - memory.available) / GB,
        }

    # Считывает нагрузку и рабочую память выбранной игры.
    def process(self, pid):
        if not pid:
            self.schetchik_processa = None
            return {}
        try:
            new_process = self.schetchik_processa is None or self.schetchik_processa.pid != pid
            if new_process:
                self.schetchik_processa = psutil.Process(pid)
            load = self.schetchik_processa.cpu_percent()
            memory = self.schetchik_processa.memory_info().rss
            return {
                "game_alive": True,
                "game_cpu_percent": None if new_process else min(100, load / (os.cpu_count() or 1)),
                "game_ram_gb": memory / GB,
            }
        except psutil.NoSuchProcess:
            self.schetchik_processa = None
            return {"game_alive": False}
        except psutil.AccessDenied:
            return {}


# Возвращает список открытых приложений для выбора игры.
def spisok_processov():
    if os.name == "nt":
        try:
            data = json.loads(
                powershell(
                    "Get-Process | Where-Object {$_.MainWindowHandle -ne 0} | "
                    "Select-Object Id,ProcessName,MainWindowTitle,Path | ConvertTo-Json -Compress"
                )
            )
            return [
                {
                    "pid": p["Id"],
                    "exe": p["ProcessName"] + ".exe",
                    "title": p.get("MainWindowTitle", ""),
                    "path": p.get("Path") or "",
                }
                for p in v_spisok(data)
            ]
        except (OSError, subprocess.SubprocessError, ValueError):
            return []
    out = []
    for path in Path("/proc").iterdir():
        if path.name.isdigit():
            try:
                out.append(
                    {
                        "pid": int(path.name),
                        "exe": (path / "comm").read_text().strip(),
                        "title": "",
                        "path": (
                            os.readlink(path / "exe") if (path / "exe").exists() else ""
                        ),
                    }
                )
            except OSError:
                pass
    return out


# Читает скорость установленных модулей памяти.
def chitat_parametry_pamyati(modules):
    configured = [chislo(m.get("ConfiguredClockSpeed")) for m in modules]
    configured = [v for v in configured if v is not None and v > 0]
    nominal = [chislo(m.get("Speed")) for m in modules]
    nominal = [v for v in nominal if v is not None and v > 0]
    return {
        "ram_speed_mhz": (
            min(configured) if configured else (min(nominal) if nominal else None)
        ),
        "ram_speed_source": (
            "configured" if configured else ("nominal" if nominal else None)
        ),
    }


# Собирает названия деталей и параметры памяти для отчёта.
def chitat_oborudovanie(nastroiki):
    system = PokazateliSistemy().system()
    rezultat = {
        "os": platform.platform(),
        "cpu": platform.processor() or "Не определён",
        "logical_cores": os.cpu_count(),
        "ram_gb": round(system["ram_total_gb"], 1),
        "gpu": "Не определена",
        "gpu_adapters": [],
        "motherboard": "Не определена",
        "ram_speed_mhz": None,
        "gpu_index": nastroiki.gpu_index,
    }
    if os.name == "nt":
        try:
            detected = adapters()
            rezultat["gpu_adapters"] = [entry.name for entry in detected]
            if rezultat["gpu_adapters"]:
                index = min(nastroiki.gpu_index, len(rezultat["gpu_adapters"]) - 1)
                rezultat["gpu"] = rezultat["gpu_adapters"][index]
                rezultat["gpu_index"] = index
                if memory := detected[index].dedicated_video:
                    rezultat["vram_gb"] = round(memory / 1024**3, 2)
        except (OSError, AttributeError):
            pass
        script = """$x = @{ cpu=(Get-CimInstance Win32_Processor | Select-Object Name);
        board=(Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product);
        memory=@(Get-CimInstance Win32_PhysicalMemory | Select-Object ConfiguredClockSpeed,Speed)};
        $x | ConvertTo-Json -Depth 5 -Compress"""
        try:
            data = json.loads(powershell(script))
            cpus = v_spisok(data.get("cpu"))
            boards = v_spisok(data.get("board"))
            rezultat["cpu"] = "; ".join(p.get("Name", "") for p in cpus) or rezultat["cpu"]
            rezultat["motherboard"] = "; ".join(
                (p.get("Manufacturer", "") + " " + p.get("Product", "")).strip()
                for p in boards
            )
            rezultat.update(chitat_parametry_pamyati(v_spisok(data.get("memory"))))
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    else:
        try:
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    rezultat["cpu"] = line.split(":", 1)[1].strip()
                    break
        except OSError:
            pass
    return rezultat


class Sborshchik:


    # Подготавливает источники показаний Windows и буфер кадров.
    def __init__(self, nastroiki, *, live=False):
        self.system = PokazateliSistemy()
        self.system.system()
        self.graphics = None
        self.frames = None
        self.live = live
        if os.name == "nt":
            try:
                self.graphics = PokazateliGPU(nastroiki.gpu_index)
            except (OSError, AttributeError):
                pass

    # Подключает сбор кадров к выбранному процессу.
    def nachat_sbor_kadrov(self, pid):
        if self.frames is None or self.frames.pid != int(pid or 0):
            self.ostanovit_sbor_kadrov()
            self.frames = SborKadrov(pid, live=self.live)
            self.frames.start()

    # Останавливает сбор кадров и возвращает накопленные данные.
    def ostanovit_sbor_kadrov(self):
        frames, self.frames = self.frames, None
        if frames is not None:
            frames.stop()
        return frames

    # Объединяет показания системы, видеокарты и счётчика кадров.
    def zamer(self, pid=None, *, capture_frames=True):
        if not capture_frames:
            self.ostanovit_sbor_kadrov()
        zamer = {
            "timestamp": time.time(),
            **self.system.system(),
            **self.system.process(pid),
        }
        if self.graphics:
            zamer.update(self.graphics.zamer())
        if capture_frames:
            self.nachat_sbor_kadrov(pid)
            zamer.update(self.frames.snapshot())
        return zamer

    # Останавливает сборщики и освобождает ресурсы Windows.
    def close(self):
        try:
            self.ostanovit_sbor_kadrov()
        finally:
            if self.graphics:
                self.graphics.close()
