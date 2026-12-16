"""Учетная запись и отчеты серверного API PCPulse 0.3."""

import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from .svyaz_s_serverom import BezPereadresatsii, OshibkaAPI, adres_servera


class NuzhenVhod(OshibkaAPI):
    pass


class UchetnayaZapis:
    def __init__(self, address):
        self.base = adres_servera(address)
        if not self.base:
            raise ValueError("Укажите адрес сервера.")
        self._token = ""
        self.user = None
        self.opener = build_opener(BezPereadresatsii())

    def ochistit(self):
        self._token = ""
        self.user = None

    def zapros(self, path, *, method="GET", payload=None, protected=True):
        if protected and not self._token:
            raise NuzhenVhod("Войдите в учетную запись.")
        headers = {"Accept": "application/json"}
        if protected:
            headers["Authorization"] = "Bearer " + self._token
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, allow_nan=False).encode("utf-8")
        request = Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=15) as response:
                raw = response.read(1_048_577)
            if len(raw) > 1_048_576:
                raise ValueError("Response too large")
            return json.loads(raw) if raw else None
        except HTTPError as exc:
            code = exc.code
            exc.close()
            if code == 401:
                if protected:
                    self.ochistit()
                    raise NuzhenVhod("Сессия истекла. Войдите снова.") from None
                raise OshibkaAPI("Неверное имя пользователя или пароль.") from None
            messages = {
                400: "Проверьте заполненные поля.",
                403: "Недостаточно прав для этой операции.",
                404: "Отчет не найден. Обновите список.",
                409: "Такое имя пользователя или название отчета уже существует.",
                429: "Слишком много запросов. Повторите позже.",
            }
            raise OshibkaAPI(messages.get(code, "Сервер не выполнил запрос. Повторите позже.")) from None
        except (OSError, ValueError):
            raise OshibkaAPI("Не удалось получить ответ сервера. Проверьте подключение и адрес.") from None

    def voiti(self, username, password, *, register=False):
        self.ochistit()
        if re.fullmatch(r"[A-Za-z0-9_]{3,32}", username) is None:
            raise ValueError("Имя: 3–32 латинские буквы, цифры или знак _.")
        if not 10 <= len(password) <= 128:
            raise ValueError("Пароль должен содержать от 10 до 128 символов.")
        credentials = {"username": username, "password": password}
        if register:
            self.zapros("/auth/register", method="POST", payload=credentials, protected=False)
        try:
            result = self.zapros("/auth/login", method="POST", payload=credentials, protected=False)
            token = result.get("access_token") if isinstance(result, dict) else None
            if not isinstance(token, str) or not token or len(token) > 128:
                raise OshibkaAPI("Сервер не подтвердил вход.")
            self._token = token
            user = self.zapros("/auth/me")
            if not isinstance(user, dict) or type(user.get("id")) is not int or not isinstance(user.get("username"), str):
                raise OshibkaAPI("Сервер не подтвердил пользователя.")
            self.user = user
            return user
        except Exception:
            self.ochistit()
            raise

    def vyiti(self):
        try:
            if self._token:
                self.zapros("/auth/logout", method="POST")
        except NuzhenVhod:
            pass
        except OshibkaAPI:
            raise OshibkaAPI("Вы вышли на этом компьютере. Сервер не подтвердил отзыв сессии; она истечет не позже чем через 24 часа после входа.") from None
        finally:
            self.ochistit()

    def spisok(self, offset=0):
        page = self.zapros("/api/v1/reports?" + urlencode({"limit": 20, "offset": offset}))
        if not isinstance(page, dict) or not isinstance(page.get("items"), list) or type(page.get("total")) is not int:
            raise OshibkaAPI("Сервер вернул неверный список отчетов.")
        for report in page["items"]:
            self._report(report)
        return page

    @staticmethod
    def _report(report):
        if (not isinstance(report, dict) or type(report.get("id")) is not int
            or not isinstance(report.get("title"), str)
            or any(type(report.get(key)) is not int for key in
                   ("cpu_percent", "gpu_percent", "ram_percent", "duration_seconds"))
            or (report.get("fps") is not None and type(report["fps"]) is not int)):
            raise OshibkaAPI("Сервер вернул неверный отчет.")
        return report

    def prochitat(self, report_id):
        return self._report(self.zapros(f"/api/v1/reports/{int(report_id)}"))

    def sohranit(self, payload, report_id=None):
        if report_id is None:
            return self.zapros("/api/v1/reports", method="POST", payload=payload)
        return self.zapros(f"/api/v1/reports/{int(report_id)}", method="PUT", payload=payload)

    def udalit(self, report_id):
        self.zapros(f"/api/v1/reports/{int(report_id)}", method="DELETE")
