from datetime import datetime, timezone

import math
from statistics import mean
from ..server.svyaz_s_serverom import OshibkaAPI, Server
from .dannye_otcheta import METRICS, stroki_sravneniya


# Собирает статистику для каждого показателя, например для загрузки CPU.
def poschitat_pokazateli(zamery):
    statistika = {}
    for pole in METRICS:
        znacheniya = []
        for zamer in zamery:
            chislo = zamer.get(pole)
            # Пропуски, логические значения и бесконечность не участвуют в расчёте.
            if isinstance(chislo, bool) or not isinstance(chislo, (int, float)):
                continue
            chislo = float(chislo)
            if math.isfinite(chislo):
                znacheniya.append(chislo)

        if not znacheniya:
            continue

        znacheniya.sort()
        kolichestvo = len(znacheniya)
        # Номер позиции округляем вверх. Индексы списка начинаются с нуля.
        indeks_p95 = math.ceil(0.95 * kolichestvo) - 1
        pokrytie = 100 * kolichestvo / len(zamery)
        statistika[pole] = {
            "mean": round(mean(znacheniya), 2),
            "max": round(znacheniya[-1], 2),
            "p95": round(znacheniya[indeks_p95], 2),
            "coverage_percent": round(pokrytie, 1),
        }

    return statistika


# Собирает статистику сеанса и запрашивает оценку сервера.
def sobrat_otchet(nastroiki, context, zamery, dlitelnost, *, frame_stats=None):
    statistika = poschitat_pokazateli(zamery)
    preduprezhdeniya = []
    igra = {
        "name": context.get("game_name") or "Не выбрана",
        "minimum": "",
        "recommended": "",
        "source": "",
    }
    oshibki = []
    polya_grafika = (
        "cpu_percent", "gpu_percent", "ram_percent", "gpu_temp",
        "fps", "frame_time_ms", "frame_time_max_ms",
    )
    # Каждая строка графика содержит время и показания за один опрос.
    liniya_vremeni = []
    for nomer, zamer in enumerate(zamery):
        stroka = {"elapsed_seconds": zamer.get("elapsed_seconds", nomer * nastroiki.interval)}
        for pole in polya_grafika:
            stroka[pole] = zamer.get(pole)
        liniya_vremeni.append(stroka)

    otchet = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": round(dlitelnost, 1),
        "sample_count": len(zamery),
        "context": context,
        "game": igra,
        "statistics": statistika,
        "warnings": preduprezhdeniya,
        "ai": None,
        "errors": oshibki,
        "frame_stats": frame_stats or {"available": False, "reason": "Кадры не получены"},
        "timeline": liniya_vremeni,
        "ai_provider": None,
        "ai_model": None,
    }

    stroki = stroki_sravneniya(otchet)
    if nastroiki.server_url:
        try:
            otvet = Server(nastroiki).analyze(otchet)
            stroki = otvet["comparison"]
            otchet["game"] = otvet.get("game") or igra
            otchet["purchase_options"] = otvet.get("purchase_options", [])
            if otvet.get("steam_error"):
                oshibki.append(otvet["steam_error"])
                preduprezhdeniya.append("Требования Steam недоступны.")
            if otvet.get("configuration_review"):
                otchet["configuration_review"] = otvet["configuration_review"]
            otchet["measurement_result"] = otvet.get("measurement_result")
            if context.get("use_gigachat"):
                otchet["ai"] = otvet.get("ai")
                otchet["ai_model"] = otvet.get("ai_model")
                otchet["ai_provider"] = "gigachat" if otchet["ai"] else None
                if otvet.get("ai_error"):
                    oshibki.append(otvet["ai_error"])
        except OshibkaAPI as oshibka:
            oshibki.append(str(oshibka))
            preduprezhdeniya.append("Анализ комплектующих недоступен.")
    otchet["requirement_comparison"] = stroki
    otchet["comparison"] = [
        {"component": component, "installed": stroka["installed"], "status": stroka["status"], "reason": stroka["note"]}
        for component, stroka in zip(("CPU", "GPU", "RAM"), stroki)
    ]
    return otchet

