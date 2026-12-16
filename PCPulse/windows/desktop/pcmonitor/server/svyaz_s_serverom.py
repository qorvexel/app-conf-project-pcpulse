import json
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class OshibkaAPI(RuntimeError):
    pass


# Проверяет и нормализует адрес сервера приложения.
def adres_servera(value):
    address = value.strip().rstrip("/")
    if not address:
        return ""
    parts = urlsplit(address)
    local = parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not parts.hostname or parts.username is not None or parts.password is not None
        or parts.query or parts.fragment
        or (parts.scheme != "https" and not (local and parts.scheme == "http"))
    ):
        raise ValueError("Укажите HTTPS-адрес сервера PCPulse. HTTP доступен только для localhost.")
    parts.port
    return address


class BezPereadresatsii(HTTPRedirectHandler):
    # Запрещает перенаправление запроса с токеном аккаунта.
    def redirect_request(self, *args, **kwargs):
        return None


class Server:
    # Подготавливает подключение к серверу PCPulse.
    def __init__(self, nastroiki):
        self.base = nastroiki.server_url
        self.auth_token = nastroiki.auth_token
        self.opener = build_opener(BezPereadresatsii())

    # Отправляет запрос к серверу и читает ответ JSON с ограничением размера.
    def zapros(self, path, *, params=None, payload=None, timeout=22, method=None, max_response=1_048_576):
        headers = {"Accept": "application/json"}
        if self.auth_token:
            headers["Authorization"] = "Bearer " + self.auth_token
        if params:
            path += "?" + urlencode(params)
        try:
            data = None
            if payload is not None:
                headers["Content-Type"] = "application/json"
                data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            zapros = Request(self.base + path, data=data, headers=headers, method=method)
            with self.opener.open(zapros, timeout=timeout) as otvet:
                rezultat = otvet.read(max_response + 1)
            if len(rezultat) > max_response:
                raise OshibkaAPI("Некорректный ответ сервера.")
            return json.loads(rezultat) if rezultat.strip() else None
        except HTTPError as exc:
            if exc.code == 404 and path.startswith("/auth/"):
                raise OshibkaAPI("На сервере недоступен вход. Проверьте адрес сервера авторизации в этой сборке.") from None
            try:
                detail = json.loads(exc.read(4096)).get("detail")
            except (OSError, ValueError, AttributeError):
                detail = None
            perevod = {
                "Invalid username or password": "Неверный логин или пароль.",
                "Authentication required": "Сеанс завершён. Перезапустите приложение и войдите снова.",
                "Username or report title already exists": "Этот логин уже занят.",
            }
            if isinstance(detail, str):
                detail = perevod.get(detail, detail)
            else:
                detail = "Сервер отклонил запрос. Проверьте логин и пароль."
            raise OshibkaAPI(detail) from None
        except (OSError, ValueError) as exc:
            raise OshibkaAPI("Не удалось связаться с сервером PCPulse.") from exc

    # Запрашивает у сервера совпадения по названию игры.
    def naiti_igry(self, name):
        rezultat = self.zapros("/api/v1/games/search", params={"name": name})
        if not isinstance(rezultat, list) or any(
            not isinstance(igra, dict) or type(igra.get("id")) is not int
            or not isinstance(igra.get("name"), str)
            for igra in rezultat
        ):
            raise OshibkaAPI("Некорректный ответ сервера.")
        return rezultat

    # Отправляет данные замера на сервер для анализа.
    def analyze(self, otchet):
        context = otchet["context"]
        hardware = context["hardware"]
        use_ai = bool(context.get("use_gigachat"))
        zapros = {
            "hardware": {
                key: hardware[key]
                for key in ("cpu", "gpu", "ram_gb", "ram_speed_mhz",
                            "ram_speed_source", "motherboard", "os", "vram_gb")
                if key in hardware
            },
            "constraints": {key: value for key, value in (context.get("constraints") or {}).items()
                            if key in ("psu", "case", "resolution", "budget")},
            "game": otchet["game"],
            "lookup_steam": bool(context.get("steam_id") or (
                context.get("game_name") and context.get("game_name") != context.get("process_exe")
            )),
            "steam_id": context.get("steam_id"),
            "process_name": context.get("process_exe") or "",
            "statistics": otchet["statistics"],
            "frame_stats": otchet["frame_stats"],
            "duration_seconds": otchet["duration_seconds"],
            "warnings": otchet["warnings"],
            "use_gigachat": use_ai,
            "timeline": otchet["timeline"],
        }
        otvet = self.zapros("/api/v1/analyze", payload=zapros, timeout=260 if use_ai else 25)
        stroki = otvet.get("comparison") if isinstance(otvet, dict) else None
        columns = ("component", "installed", "required", "status", "note")
        if not isinstance(stroki, list) or len(stroki) not in (4, 5) or any(
            not isinstance(stroka, dict) or stroka.get("severity") not in ("pass", "fail", "unknown")
            or any(not isinstance(stroka.get(key), str) for key in columns)
            for stroka in stroki
        ):
            raise OshibkaAPI("Некорректный ответ сервера.")
        return otvet
