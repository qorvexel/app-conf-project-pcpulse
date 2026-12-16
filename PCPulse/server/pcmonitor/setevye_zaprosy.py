import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class OshibkaAPI(RuntimeError):
    pass


# Отправляет HTTP-запрос и читает JSON-ответ.
def zapros_json(url, *, params=None, payload=None, form=None, headers=None, timeout=25, context=None):
    if params:
        url += "?" + urlencode(params)
    data = None
    content_type = "application/json"
    if form is not None:
        data = urlencode(form).encode()
        content_type = "application/x-www-form-urlencoded"
    elif payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode()
    zapros = Request(url, data=data, headers={"Content-Type": content_type, **(headers or {})})
    try:
        with urlopen(zapros, timeout=timeout, context=context) as otvet:
            body = otvet.read(4_000_001)
        if len(body) > 4_000_000:
            raise OshibkaAPI("Некорректный ответ сервиса.")
        return json.loads(body)
    except HTTPError as exc:
        raise OshibkaAPI(f"Ошибка HTTP {exc.code}.") from exc
    except OSError as exc:
        raise OshibkaAPI("Не удалось подключиться к сервису.") from exc
    except ValueError as exc:
        raise OshibkaAPI("Некорректный ответ сервиса.") from exc
