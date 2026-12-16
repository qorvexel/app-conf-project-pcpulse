from configparser import ConfigParser, Error as IniError
from dataclasses import dataclass, field
from pathlib import Path
import os
import sys

from .server.svyaz_s_serverom import adres_servera
from .server.podklyuchenie import ADRES_SERVERA, ADRES_AVTORIZATSII

VERSION = "0.10.49"

_source_root = Path(__file__).resolve().parent.parent
ROOT = Path(
    os.environ.get(
        "PCMONITOR_ROOT",
        _source_root,
    )
)
ASSETS = Path(getattr(sys, "_MEIPASS", ROOT))


@dataclass(frozen=True)
class Nastroiki:
    gpu_index: int = 0
    interval: float = 2.0
    config_file: Path = ROOT / "config.ini"
    server_url: str = ADRES_SERVERA
    auth_url: str = ADRES_AVTORIZATSII
    auth_token: str = field(default="", repr=False)

    # Читает только локальные настройки мониторинга. Подключение уже задано в коде.
    @classmethod
    def load(cls, path=None):
        path = Path(path or ROOT / "config.ini")
        ini = ConfigParser(interpolation=None)
        try:
            ini.read(path, encoding="utf-8-sig")
            gpu_index = max(0, ini.getint("monitoring", "gpu_index", fallback=0))
        except (IniError, ValueError):
            raise ValueError("Проверьте gpu_index в разделе monitoring файла config.ini.") from None
        return cls(
            gpu_index=gpu_index,
            config_file=path,
            server_url=adres_servera(ADRES_SERVERA),
            auth_url=adres_servera(ADRES_AVTORIZATSII),
        )
