import math
import re

METRICS = {
    "fps": "FPS",
    "frame_time_ms": "Интервал кадров, мс",
    "cpu_percent": "CPU, %",
    "gpu_percent": "GPU, %",
    "ram_percent": "RAM, %",
    "ram_used_gb": "Занято RAM, ГиБ",
    "gpu_temp": "Температура GPU, °C",
    "vram_used_mb": "Занято VRAM, МиБ",
    "gpu_clock_mhz": "Частота GPU, МГц",
    "gpu_power_w": "Мощность GPU, Вт",
    "game_cpu_percent": "CPU процесса игры, % всей системы",
    "game_ram_gb": "RAM процесса, ГиБ",
}




# Форматирует число с единицей измерения или показывает прочерк.
def format_chisla(value, unit="", precision=1):
    return (
        f"{value:.{precision}f}{unit}"
        if isinstance(value, (int, float))
        else "Нет данных"
    )


# Готовит основные показатели для карточек отчёта.
def glavnye_pokazateli(otchet):
    frames = otchet.get("frame_stats") or {}
    stats = otchet["statistics"]
    fps = frames.get("average_fps") if frames.get("available") else None
    return [
        (
            "Средний FPS",
            format_chisla(fps),
            "Среднее за сеанс",
        ),
        (
            "1% low FPS",
            format_chisla(frames.get("one_percent_low_fps")),
            "FPS по 1% кадров с самым долгим временем отрисовки",
        ),
        (
            "Время кадра",
            format_chisla(
                frames.get(
                    "mean_frame_time_ms", stats.get("frame_time_ms", {}).get("mean")
                ),
                " мс",
            ),
            "Среднее время между кадрами, в миллисекундах",
        ),
        (
            "GPU · максимум",
            format_chisla(stats.get("gpu_temp", {}).get("max"), " °C", 0),
            "Максимальная измеренная температура GPU",
        ),
    ]


# Готовит подпись и оформление статуса анализа GigaChat.
def status_gigachat(otchet):
    if (otchet.get("ai") or {}).get("response_quality") == "partial":
        return (
            "Ответ GigaChat получен частично",
            " ".join(otchet["ai"].get("limitations", [])),
        )
    if otchet.get("ai"):
        return (
            "Анализ GigaChat выполнен",
            "Выводы модели показаны отдельно от измерений.",
        )
    if otchet["context"].get("use_gigachat"):
        return ("GigaChat недоступен", " ".join(otchet.get("errors", [])))
    return (
        "Отчёт по измерениям",
        "Показаны результаты замеров и анализа по правилам.",
    )


COMPONENT_NAMES = {
    "GPU": "Видеокарта",
    "CPU": "Процессор",
    "RAM": "Оперативная память",
    "PSU": "Блок питания",
    "SSD": "Накопитель",
    "cooling": "Охлаждение",
}


# Выделяет из текста Steam требования к отдельным компонентам.
def polya_trebovanii(text):
    matches = list(
        re.finditer(
            r"\b(OS|Processor|CPU|Memory|RAM|Graphics|GPU|RAM Speed|Memory Speed|Frequency|Storage|DirectX|Network|Additional Notes)\s*:",
            text or "",
            flags=re.I,
        )
    )
    rezultat = []
    names = {
        "os": "Операционная система",
        "processor": "Процессор",
        "cpu": "Процессор",
        "memory": "Оперативная память",
        "ram": "Оперативная память",
        "graphics": "Видеокарта",
        "gpu": "Видеокарта",
        "ram speed": "Скорость оперативной памяти",
        "memory speed": "Скорость оперативной памяти",
        "frequency": "Скорость оперативной памяти",
    }
    for i, match in enumerate(matches):
        value = text[
            match.end() : matches[i + 1].start() if i + 1 < len(matches) else len(text)
        ].strip()
        key = match.group(1).lower()
        if key in names:
            rezultat.append((names[key], value))
    return rezultat


# Подбирает пояснение по результату сравнения компонента.
def _primechanie_k_trebovaniyu(severity):
    return {
        "pass": "Компонент подходит по требованиям игры.",
        "fail": "Компонент слабее рекомендованного.",
    }.get(severity, "Данных для сравнения недостаточно.")


# Готовит строки сравнения, в том числе для отчётов без оценки сервера.
def stroki_sravneniya(otchet):
    stored = otchet.get("requirement_comparison")
    if stored is not None:
        return [
            dict(stroka, note=_primechanie_k_trebovaniyu(stroka["severity"]) if stroka["component"] in ("Процессор", "Видеокарта")
                 else stroka.get("note", ""))
            for stroka in stored if stroka["component"] != "Скорость оперативной памяти"
        ]

    hw = otchet["context"]["hardware"]
    required = dict(polya_trebovanii(otchet["game"].get("recommended", "")))
    return [
        {
            "component": component, "installed": installed or "Не определён",
            "required": required.get(key) or "Не указано игрой",
            "status": "Недостаточно данных", "severity": "unknown", "note": "",
        }
        for component, installed, key in (
            ("Процессор", hw.get("cpu"), "Процессор"),
            ("Видеокарта", hw.get("gpu"), "Видеокарта"),
            ("Объём оперативной памяти", format_chisla(hw.get("ram_gb"), " ГиБ"), "Оперативная память"),
            ("Операционная система", hw.get("os"), "Операционная система"),
        )
    ]


# Готовит краткий итог из ответа GigaChat или сохранённых данных отчёта.
def kratkii_itog(otchet):
    value = (otchet.get("ai") or {}).get(
        "summary"
    ) or ""
    value = re.sub(
        r"(?:при|в)\s+разрешени[иея]\s*\d{3,5}\s*[x×]\s*\d{3,5}", "", value, flags=re.I
    )
    value = re.sub(r"\b\d{3,5}\s*[x×]\s*\d{3,5}\b", "", value)
    value = " ".join(value.split()).strip(" ,;")
    value = re.sub(r"\s+([.,;!?])", r"\1", value)
    first = re.split(r"(?<=[.!?])\s+", value, maxsplit=1)[0]
    return first if len(first) <= 160 else first[:157].rsplit(" ", 1)[0] + "…"


# Готовит карточки с оценками и причинами замены компонентов.
def otsenki_komplektuyushchih(otchet, *, ai=False):
    if ai:
        reviews = {
            review.get("component"): review
            for review in (otchet.get("ai") or {}).get("component_reviews", [])
            if isinstance(review, dict)
        }
    else:
        reviews = otchet.get("configuration_review") or {}
    statuses = {
        "pass": "Обновление не требуется",
        "upgrade": "Стоит обновить",
        "check": "Нужна проверка",
        "no_data": "Недостаточно данных",
    }
    hw = otchet["context"]["hardware"]
    constraints = otchet["context"].get("constraints", {})
    installed = {
        "CPU": hw.get("cpu"),
        "GPU": hw.get("gpu"),
        "RAM": format_chisla(hw.get("ram_gb"), " ГиБ"),
        "PSU": constraints.get("psu") or hw.get("psu") or "Не указан",
    }
    stroki = []
    for category in ("CPU", "GPU", "RAM", "PSU"):
        item = reviews.get(category, {})
        if ai and category == "PSU" and installed["PSU"] == "Не указан":
            item = {
                "verdict": "no_data",
                "reason": "Укажите модель и мощность БП в настройках. Исправность БП программно не проверяется.",
            }
        verdict = item.get("verdict", "no_data")
        if not ai and verdict not in ("pass", "upgrade") and not item.get("confirmed"):
            continue
        stroki.append(
            {
                "category": category,
                "component": COMPONENT_NAMES[category],
                "installed": installed[category] or "Не определён",
                "verdict": verdict,
                "status": statuses.get(verdict, "Нужна проверка") if ai else REVIEW_STYLES.get(verdict, REVIEW_STYLES["check"])[0],
                "candidate": item.get("candidate", ""),
                "compatibility": item.get("compatibility", []),
                "specs": item.get("specs", ""),
                "reason": item.get("reason")
                or (
                    "Укажите модель и мощность БП в настройках. Исправность БП программно не проверяется."
                    if category == "PSU"
                    else "Модель не вернула отдельную оценку этого компонента."
                ),
            }
        )
    return stroki


# Соединяет название детали и характеристики для карточки.
def nazvanie_zameny(upgrade, *, key="model"):
    return " · ".join(filter(None, (upgrade[key], upgrade.get("specs"))))


# Группирует варианты покупки по типу комплектующих.
def gruppy_pokupok(otchet):
    grouped = {}
    for upgrade in otchet.get("purchase_options") or []:
        grouped.setdefault(upgrade["component"], []).append(upgrade)
    return [(category, grouped[category]) for category in COMPONENT_NAMES if category in grouped]


# Приводит сохранённый отчёт к текущему формату отображения.
def podgotovit_otchet(otchet):

    # Убирает температуру CPU из старых показателей.
    def bez_datchika(values):
        return {key: value for key, value in values.items() if key != "cpu_temp"}

    # Находит устаревшие предупреждения о температуре CPU.
    def staroe_primechanie(message):
        return message.startswith((
            "Температура CPU:",
            "Температура CPU в этом сеансе",
            "CPU: температура достигает ",
            "CPU: сначала проверьте охлаждение и допустимую температуру",
        ))

    rezultat = dict(otchet)
    if "requirement_comparison" in otchet:
        rezultat["requirement_comparison"] = stroki_sravneniya(otchet)
    rezultat["statistics"] = bez_datchika(otchet["statistics"])
    if "timeline" in otchet:
        rezultat["timeline"] = [bez_datchika(zamer) for zamer in otchet["timeline"]]
    if "warnings" in otchet:
        rezultat["warnings"] = [note for note in otchet["warnings"] if not staroe_primechanie(note)]
    return rezultat


# Формирует примечания об условиях замера и полноте данных.
def usloviya_zamera(otchet):
    notes = []
    stats = otchet["statistics"]
    if "fps" not in stats and not (otchet.get("frame_stats") or {}).get("available"):
        notes.append(
            (otchet.get("frame_stats") or {}).get("reason")
            or "Кадры игры не получены. Проверьте выбранный процесс."
        )
    for message in otchet.get("warnings", []):
        if any(
            term in message
            for term in [
                "90% и выше",
                "не менее чем",
                "Процесс игры подтверждён",
                "Кандидаты для покупки отключены",
                "Требования Steam недоступны",
            ]
        ):
            notes.append(message)
    frame = otchet.get("frame_stats") or {}
    if frame.get("percentiles_capped"):
        notes.append(
            "Очень большой сеанс: процентили рассчитаны по первым миллиону кадров выбранного потока."
        )
    if frame.get("events_or_buffers_lost"):
        notes.append("Windows сообщила о потере событий ETW. Статистика FPS может быть неполной.")
    return notes


# Показывает действия, рассчитанные сервером.
def chto_poprobovat(otchet):
    return (otchet.get("measurement_result") or {}).get("steps", [])


# Форматирует время графика в минутах и секундах.
def format_vremeni(seconds):
    seconds = max(0, int(round(seconds)))
    return f"{seconds//60:02}:{seconds%60:02}"


# Восстанавливает время каждой точки по данным замера или шагу опроса.
def vremya_zamerov(zamery, interval=2):

    first_stamp = next(
        (
            p["timestamp"]
            for p in zamery
            if isinstance(p.get("timestamp"), (int, float))
            and math.isfinite(p["timestamp"])
        ),
        None,
    )
    times = []
    for i, point in enumerate(zamery):
        proshlo = point.get("elapsed_seconds")
        stamp = point.get("timestamp")
        if not isinstance(proshlo, (int, float)) or not math.isfinite(proshlo):
            proshlo = (
                stamp - first_stamp
                if first_stamp is not None
                and isinstance(stamp, (int, float))
                and math.isfinite(stamp)
                else i * interval
            )
        times.append(max(0, float(proshlo)))
    return times


# Собирает ряды показателей и определяет верхнюю границу шкалы.
def znacheniya_grafika(zamery, keys, percent):
    values = {
        key: [
            value if isinstance(value := point.get(key), (int, float)) and math.isfinite(value)
            else None
            for point in zamery
        ]
        for key in keys
    }
    peak = 20 if percent else max(
        (value for series in values.values() for value in series if value is not None),
        default=20,
    )
    return (100 if percent else max(20, peak * 1.1)), values


# Подбирает отметки времени с учётом ширины графика.
def metki_vremeni(start, end, width=720):
    if end <= start:
        end = start + 1
    target = (end - start) / max(2, min(8, int(width / 110)))
    steps = [1, 2, 5, 10, 15, 20, 30, 60, 90, 120, 180, 300, 600, 900, 1800, 3600]
    step = next((v for v in steps if v >= target), math.ceil(target / 3600) * 3600)
    ticks = [start]
    value = math.ceil(start / step) * step
    while value < end:
        if value > start and (value - start) / (end - start) * width >= 48:
            ticks.append(value)
        value += step
    if len(ticks) > 1 and (end - ticks[-1]) / (end - start) * width < 48:
        ticks.pop()
    ticks.append(end)
    return [(value, format_vremeni(value)) for value in ticks]


# Читает готовые карточки из ответа сервера.
def kartochki_zamera(otchet):
    return (otchet.get("measurement_result") or {}).get("cards", [])


# Показывает итог сервера или состояние ожидания анализа.
def itog_po_pravilam(otchet):
    return (otchet.get("measurement_result") or {}).get(
        "result", ("no_data", "Анализ пока недоступен", "#929298")
    )


REVIEW_STYLES = {
    "pass": ("Оставить", "#75edaa", "#142c1d"),
    "upgrade": ("Обновить", "#ffb47a", "#3b2d21"),
    "check": ("Проверить", "#e7cb86", "#373321"),
    "no_data": ("Уточнить данные", "#b6b6c0", "#2a2a30"),
}

