from configparser import ConfigParser, Error as IniError
from dataclasses import dataclass, field
from pathlib import Path
import os
import sys
from tempfile import NamedTemporaryFile
from uuid import UUID, uuid4

from .server.svyaz_s_serverom import adres_servera

VERSION = "0.10.46"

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
    server_url: str = ""
    server_token: str = field(default="", repr=False)
    installation_id: str = field(default="", repr=False)

    # Читает настройки клиента из config.ini и подставляет значения по умолчанию.
    @classmethod
    def load(cls, path=None):
        path = Path(path or ROOT / "config.ini")
        ini = ConfigParser(interpolation=None)
        try:
            ini.read(path, encoding="utf-8-sig")
            address = adres_servera(ini.get("server", "url", fallback=""))
            token = os.getenv("PCPULSE_API_TOKEN", ini.get("server", "token", fallback="")).strip()
            installation = ini.get("server", "installation_id", fallback="").strip()
            if address and not installation:
                installation = uuid4().hex
                ini.set("server", "installation_id", installation)
                with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temporary:
                    ini.write(temporary)
                try:
                    Path(temporary.name).replace(path)
                finally:
                    Path(temporary.name).unlink(missing_ok=True)
            return cls(
                gpu_index=max(0, ini.getint("monitoring", "gpu_index", fallback=0)),
                config_file=path,
                server_url=address,
                server_token=token,
                installation_id=UUID(installation).hex if installation else "",
            )
        except (IniError, ValueError):
            raise ValueError(
                "Проверьте формат config.ini: разделы, имена параметров и числовые настройки."
            ) from None
