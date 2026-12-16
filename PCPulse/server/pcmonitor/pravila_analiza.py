from functools import lru_cache
from math import isfinite
import re
from statistics import median

from .rangi import nazvanie_detali, sravnit_trebovanie, imena_modelei, detali_kataloga
from .chtenie_trebovanii import trebuemaya_pamyat

WINDOW_SECONDS = 10
GPU_WARNING = 85
RAM_WARNING = 90
RAM_UPGRADE = 95
TARGET_FPS = 60
HIGH_LOAD = 95


# Проверяет, что показание числовое и конечное.
def is_number(value):
    return type(value) in (int, float) and isfinite(value)


# Ищет длительные отклонения в последовательности замеров.
def proverit_zamery(liniya_vremeni):
    tochki = [
        (zamer["elapsed_seconds"], zamer)
        for zamer in liniya_vremeni
        if isinstance(zamer, dict) and is_number(zamer.get("elapsed_seconds"))
    ]
    tochki.sort(key=lambda point: point[0])
    gaps = [b[0] - a[0] for a, b in zip(tochki, tochki[1:]) if b[0] > a[0]]
    gap_limit = min(10, 2 * (median(gaps) if gaps else 2))
    observed = sum(gap for gap in gaps if gap <= gap_limit)
    fps_seconds = gpu_limit_seconds = gpu_temperature_seconds = 0
    streaks = {}
    triggered = set()
    predydushchee = None
    for at, point in tochki:
        fps = point.get("fps")
        ram = point.get("ram_percent")
        load = point.get("gpu_percent")
        temperature = point.get("gpu_temp")
        valid_fps = is_number(fps) and fps > 0
        low = valid_fps and fps < TARGET_FPS
        measured_temperature = is_number(temperature)
        hot = measured_temperature and temperature >= GPU_WARNING
        full = is_number(ram) and ram >= RAM_UPGRADE
        limited = low and is_number(load) and load >= HIGH_LOAD
        cpu_load = point.get("cpu_percent")
        states = {
            "fps": valid_fps, "limited": limited, "temperature": measured_temperature,
            "low": low, "hot": hot, "ram_low": full and low,
            "ram_high": is_number(ram) and ram >= RAM_WARNING,
            "cpu_low": low and is_number(cpu_load) and cpu_load >= HIGH_LOAD and not limited,
        }
        if predydushchee is None or at - predydushchee[0] > gap_limit:
            streaks.clear()
        else:
            span = at - predydushchee[0]
            if valid_fps and predydushchee[1]["fps"]:
                fps_seconds += span
            if limited and predydushchee[1]["limited"]:
                gpu_limit_seconds += span
                if measured_temperature and predydushchee[1]["temperature"]:
                    gpu_temperature_seconds += span
        for key in ("low", "hot", "ram_low", "ram_high", "cpu_low"):
            if not states[key]:
                streaks.pop(key, None)
            elif at - streaks.setdefault(key, at) >= WINDOW_SECONDS:
                triggered.add(key)
        predydushchee = (at, states)

    fps_known = fps_seconds >= 30 and fps_seconds >= 0.8 * observed
    return {
        "fps_known": fps_known,
        "fps_low": "low" in triggered,
        "gpu_limited": fps_known and "low" in triggered and gpu_limit_seconds >= 0.5 * fps_seconds,
        "gpu_hot": "hot" in triggered,
        "gpu_temperature_known": gpu_limit_seconds > 0 and gpu_temperature_seconds >= 0.8 * gpu_limit_seconds,
        "ram_pressure": "ram_low" in triggered,
        "ram_high": "ram_high" in triggered,
        "cpu_pressure": fps_known and "cpu_low" in triggered,
    }


# Выбирает модель из рекомендуемых требований игры.
def model_iz_trebovanii(stroka, category, installed):
    if stroka.get("severity") != "fail" or not installed:
        return ""
    options = imena_modelei(stroka.get("required", ""), category)
    if category == "GPU":
        preferred = ("rx", "radeon") if "radeon" in installed.casefold() else ("rtx", "gtx")
        options.sort(key=lambda model: not model.startswith(preferred))
    return nazvanie_detali(options[0]) if options else ""


# Определяет действия для CPU, GPU и ОЗУ по требованиям и замерам.
def sobrat_otsenki(context, igra, stroki, priznaki, *, gpu_replacement=""):
    hardware = context.get("hardware") or {}
    severity = {stroka["component"]: stroka for stroka in stroki}
    cpu = severity.get("Процессор", {})
    gpu = severity.get("Видеокарта", {})
    ram = severity.get("Объём оперативной памяти", {})

    # Формирует решение по одному компоненту.
    def reshenie(state="no_data", reason="", candidate="", *, confirmed=False):
        return {"verdict": state, "reason": reason, "candidate": candidate, "confirmed": confirmed}

    ram_busy = priznaki.get("ram_high") or priznaki.get("ram_pressure")
    cpu_state = reshenie()
    if priznaki.get("cpu_pressure") and ram_busy:
        cpu_state = reshenie("check", "Сначала освободи оперативную память и повтори тест.", confirmed=True)
    elif cpu.get("severity") == "fail":
        reason = "Процессор слабее рекомендованного."
        if priznaki.get("cpu_pressure"):
            reason += f" Загрузка от {HIGH_LOAD}% при FPS ниже {TARGET_FPS}."
        cpu_state = reshenie("upgrade", reason, model_iz_trebovanii(cpu, "CPU", hardware.get("cpu")))
    elif priznaki.get("cpu_pressure"):
        cpu_state = reshenie(
            "check",
            f"Загрузка процессора от {HIGH_LOAD}% при FPS ниже {TARGET_FPS}. "
            "Проверь загрузку фоновых процессов и попробуй уменьшить дальность прорисовки.",
            confirmed=True,
        )
    elif cpu.get("severity") == "pass":
        cpu_state = reshenie("pass", "Процессор подходит.")

    gpu_state = reshenie()
    if priznaki.get("gpu_hot"):
        gpu_state = reshenie("check", f"Температура от {GPU_WARNING} °C. Проверь вентиляторы и пылевые фильтры, затем повтори тест.", confirmed=True)
    elif priznaki.get("gpu_limited") and ram_busy:
        gpu_state = reshenie("check", "Сначала освободи оперативную память и повтори тест.", confirmed=True)
    elif gpu.get("severity") == "fail":
        gpu_state = reshenie(
            "upgrade",
            f"Текущая видеокарта слабее рекомендованной для игры ({gpu.get('required') or 'модель не указана'}). "
            "Если устраивает качество на низких настройках, продолжай играть с текущей картой.",
            model_iz_trebovanii(gpu, "GPU", hardware.get("gpu"))
        )
    elif priznaki.get("gpu_limited"):
        gpu_state = reshenie(
            "upgrade" if gpu_replacement and priznaki.get("gpu_temperature_known") else "check",
            f"Во время просадок ниже {TARGET_FPS} FPS видеокарта была загружена от {HIGH_LOAD}%. "
            "Сначала попробуй снизить масштаб рендера или качество эффектов. "
            "Если FPS по-прежнему низкий, более быстрая карта может помочь.",
            gpu_replacement if priznaki.get("gpu_temperature_known") else "", confirmed=True,
        )
    elif gpu.get("severity") == "pass" and priznaki.get("fps_known") and not priznaki.get("fps_low"):
        gpu_state = reshenie("pass", "Видеокарта подходит. FPS в норме.")

    required_ram = trebuemaya_pamyat(igra.get("recommended", ""))
    ram_state = reshenie()
    if ram.get("severity") == "fail" and required_ram:
        ram_state = reshenie("upgrade", "Памяти меньше, чем требуется игре.", f"{required_ram:g} ГБ")
    elif ram_busy:
        ram_state = reshenie(
            "check", f"Память занята на {RAM_WARNING}% и выше. Закрой лишние приложения "
            "и повтори тест. Дополнительная память имеет смысл, если высокая занятость повторяется.",
            confirmed=True,
        )
    elif ram.get("severity") == "pass":
        ram_state = reshenie("pass", "Оперативной памяти хватает.")

    return {"CPU": cpu_state, "GPU": gpu_state, "RAM": ram_state, "PSU": reshenie()}


# Находит материнскую плату по названию из Windows.
def naiti_platu(katalog, detected):
    # Приводит имя платы к виду для сравнения.
    def normalizovannoe_nazvanie(text):
        return " ".join(re.findall(r"[a-z0-9]+", (text or "").casefold()))

    text = normalizovannoe_nazvanie(detected)
    candidates = [plata for plata in katalog["board"] if re.search(r"(?:^| )" + normalizovannoe_nazvanie(plata["name"].split(" ", 1)[1]) + r"(?: ms [a-z0-9]+)?$", text)]
    return max(candidates, key=lambda plata: len(plata["name"]), default=None)


# Находит варианты видеокарты по модели и объёму памяти.
def varianty_videokarty(katalog, detected, vram_gb=None):
    names = imena_modelei(detected or "", "GPU")
    memory_type = re.search(r"\bGDDR[567]X?\b", detected or "", re.I)
    return [
        gpu for gpu in katalog["gpu"]
        if (gpu["model"] in names or f"{gpu['model']} {gpu['vram_gb']}gb" in names)
        and (not vram_gb or abs(gpu["vram_gb"] - vram_gb) < 0.5)
        and (not memory_type or gpu["vram_type"] == memory_type[0].upper())
    ]


# Группирует доступные детали по категориям.
@lru_cache(maxsize=1)
def katalog_komplektuyushchih():
    katalog = {key: [] for key in ("board", "cpu", "ram", "gpu")}
    for part in detali_kataloga():
        if not part.get("reference_only"):
            katalog[part["category"]].append(part)
    for category in ("cpu", "gpu"):
        katalog[category].sort(key=lambda item: (
            -item.get("rank", -1), item["name"], item.get("vram_gb", 0)
        ))
    return katalog


# Находит точные модели из текста в каталоге.
def modeli_iz_kataloga(katalog, category, name, vram_gb=None):
    if category == "GPU":
        return varianty_videokarty(katalog, name, vram_gb)
    keys = imena_modelei(name or "", "CPU")
    return [item for item in katalog["cpu"] if item["model"] in keys]


# Сравнивает видеопамять и числовой ранг двух моделей.
def sravnit_rangi(tekushchee, target):
    if tekushchee["id"] == target["id"]:
        return True
    if tekushchee.get("vram_gb", 0) < target.get("vram_gb", 0):
        return False
    if "rank" not in tekushchee or "rank" not in target:
        return None
    return tekushchee["rank"] >= target["rank"]


# Проверяет, подходит ли имеющаяся деталь под требования игры.
def sootvetstvuet_trebovaniyu(katalog, category, current_name, required, *, vram_gb=None):
    actual = modeli_iz_kataloga(katalog, category, current_name, vram_gb)
    alternatives = imena_modelei(required, category)
    if not actual or not alternatives:
        return sravnit_trebovanie(current_name or "", required, category)
    outcomes = []
    for item in actual:
        outcomes_for_item = []
        for model in alternatives:
            targets = modeli_iz_kataloga(katalog, category, model)
            if targets:
                outcomes_for_item.extend(sravnit_rangi(item, target) for target in targets)
            else:
                name = item["name"]
                if category == "GPU":
                    name += f" {item['vram_gb']} GB"
                outcomes_for_item.append(sravnit_trebovanie(name, model, category))
        outcomes.append(True if True in outcomes_for_item else
                        (None if None in outcomes_for_item else False))
    if all(value is True for value in outcomes):
        return True
    if all(value is False for value in outcomes):
        return False
    return None


# Строит таблицу сравнения с требованиями игры.
def sravnit_s_trebovaniyami(context, igra):
    katalog = katalog_komplektuyushchih()
    hardware = context["hardware"]
    stroki = stroki_trebovanii({"context": context, "game": igra})
    for category, stroka in zip(("CPU", "GPU"), stroki):
        if stroka["required"] == "Не указано игрой":
            continue
        meets = sootvetstvuet_trebovaniyu(
            katalog, category, hardware.get(category.lower()), stroka["required"],
            vram_gb=hardware.get("vram_gb"),
        )
        if meets is None:
            stroka.update(severity="unknown", status="Недостаточно данных", note="Данных для сравнения недостаточно.")
        else:
            stroka.update(severity="pass" if meets else "fail",
                       status="Соответствует" if meets else "Не соответствует",
                       note="Компонент подходит по требованиям игры." if meets else "Компонент слабее рекомендованного.")
    return stroki


# Выбирает процессоры по сокету и чипсету платы.
def podhodyashchie_processory(katalog, plata):
    if not plata:
        return []
    return [
        item for item in katalog["cpu"]
        if item["socket"] == plata["socket"] and plata["chipset"] in item["chipsets"]
    ]


# Выбирает память по типу, объёму, слотам и скорости.
def podhodyashchaya_pamyat(katalog, plata):
    if not plata:
        return katalog["ram"]
    return [
        item for item in katalog["ram"] if item["memory_type"] == plata["memory_type"]
        and item["capacity_gb"] <= plata["max_memory_gb"]
        and item["module_count"] <= plata["memory_slots"]
        and (not plata.get("max_memory_speed_mts") or not item.get("speed_mts")
             or item["speed_mts"] <= plata["max_memory_speed_mts"])
    ]


# Находит ближайшую более производительную модель.
def podobrat_po_rangu(tekushchee, options, multiplier):
    if not tekushchee or any("rank" not in item for item in tekushchee):
        return ""
    minimum = max(item["rank"] for item in tekushchee) * multiplier
    memory = max(item.get("vram_gb", 0) for item in tekushchee)
    choices = [item for item in options if "rank" in item and item["rank"] >= minimum
               and item.get("vram_gb", 0) >= memory]
    best = min(choices, key=lambda item: (item["rank"], item["id"]), default=None)
    return best["name"].removeprefix("GeForce ") if best else ""


# Уточняет модели замены и оценку мощности БП.
def utochnit_zameny(context, review, stroki, katalog, plata, ram_kits):
    hardware = context.get("hardware") or {}
    constraints = context.get("constraints") or {}
    cpu = review["CPU"]
    stroka = stroki[0]
    if cpu["verdict"] == "upgrade" and stroka["severity"] == "fail":
        if plata:
            candidates = [option for option in podhodyashchie_processory(katalog, plata)
                          if sootvetstvuet_trebovaniyu(katalog, "CPU", option["name"], stroka["required"]) is True]
            if candidates:
                cpu["candidate"] = min(candidates, key=lambda item: item.get("rank", float("inf")))["name"]
            else:
                cpu.update(verdict="check", candidate="", confirmed=True,
                           reason="Процессор слабее рекомендованного. Для этой платы замены в каталоге нет.")
        elif cpu["candidate"]:
            cpu["reason"] += " Уточните совместимость с материнской платой."

    gpu = review["GPU"]
    if gpu["candidate"]:
        candidates = varianty_videokarty(katalog, gpu["candidate"])
    else:
        candidates = varianty_videokarty(katalog, hardware.get("gpu"), hardware.get("vram_gb"))
    if len(candidates) == 1:
        item = candidates[0]
        if gpu["verdict"] == "upgrade":
            gpu["specs"] = f"{item['vram_gb']} ГБ"
        required = item.get("psu_w")
        psu = re.search(r"\b(\d{3,4})\s*(?:вт|w)\b", constraints.get("psu") or hardware.get("psu") or "", re.I)
        if required and psu:
            watts = int(psu[1])
            if watts < required:
                review["PSU"].update(
                    verdict="check", confirmed=True, reason=f"{watts} Вт при рекомендуемых {required} Вт."
                )
            else:
                review["PSU"].update(verdict="pass", reason="Мощности блока питания хватает.")
        elif required and gpu["verdict"] == "upgrade":
            review["PSU"].update(
                verdict="check", confirmed=True, reason=f"Для новой видеокарты рекомендуется БП от {required} Вт."
            )

    ram = review["RAM"]
    if plata and ram["verdict"] == "upgrade":
        size = float(ram["candidate"].split()[0])
        options = [item for item in ram_kits if item["capacity_gb"] >= size]
        if options:
            ram["candidate"] = min(options, key=lambda item: (item["capacity_gb"], abs(item["module_count"] - 2)))["name"]
        else:
            ram.update(verdict="check", candidate="", confirmed=True,
                       reason="Подходящий комплект ОЗУ нужного объёма отсутствует в каталоге.")
    return review


# Проверяет совместимость конкретной модели перед показом в отчёте.
def proverit_sovmestimost(katalog, plata, category, model):
    if not plata or not isinstance(model, str) or not model:
        return []

    if category == "GPU":
        variants = varianty_videokarty(katalog, model)
        slot = plata.get("slot_form")
        # Число линий карты не определяет физическую длину её разъёма.
        if not slot or not variants or any(slot != card.get("slot_form") for card in variants):
            return []
        return [
            {"status": "pass", "text": f"Слот PCIe ×{slot[1:]} подходит"},
            {"status": "check", "text": "Проверьте размер видеокарты"},
        ]

    if category == "CPU":
        matches = modeli_iz_kataloga(katalog, "CPU", model)
        supported = podhodyashchie_processory(katalog, plata)
        if len(matches) != 1 or matches[0] not in supported:
            return []
        return [
            {"status": "pass", "text": f"Сокет {plata['socket']} совпадает"},
            {"status": "pass", "text": f"Чипсет {plata['chipset']} подходит по каталогу"},
        ]

    if category == "RAM":
        kit = next((item for item in podhodyashchaya_pamyat(katalog, plata)
                    if item["name"].casefold() == model.casefold()), None)
        if not kit:
            return []
        speed, limit = kit.get("speed_mts"), plata.get("max_memory_speed_mts")
        speed_check = (
            {"status": "pass", "text": f"{speed} МТ/с в пределах заявленных {limit} МТ/с"}
            if speed and limit else
            {"status": "check", "text": "Проверьте поддерживаемую скорость памяти"}
        )
        return [
            {"status": "pass", "text": f"Тип памяти {kit['memory_type']} совпадает"},
            {"status": "pass", "text": f"{kit['capacity_gb']} ГБ и {kit['module_count']} модулей подходят"},
            speed_check,
        ]
    return []


# Оставляет только модели GigaChat, подтверждённые каталогом.
def proverit_sovety_gigachat(context, zameny):
    katalog = katalog_komplektuyushchih()
    plata = naiti_platu(katalog, context["hardware"].get("motherboard"))
    verified = []
    for item in zameny:
        if not isinstance(item, dict):
            continue
        category = item.get("component")
        model = item.get("model")
        checks = proverit_sovmestimost(katalog, plata, category, model)
        if checks:
            verified.append({**item, "compatibility": checks})
    return verified


# Собирает итоговую оценку и проверяет предложенные модели.
def otsenit_komplektuyushchie(context, igra, stroki, priznaki):
    katalog = katalog_komplektuyushchih()
    hardware = context["hardware"]
    plata = naiti_platu(katalog, hardware.get("motherboard"))
    ram_kits = podhodyashchaya_pamyat(katalog, plata)

    gpu_replacement = ""
    if priznaki.get("gpu_limited"):
        installed = varianty_videokarty(katalog, hardware.get("gpu"), hardware.get("vram_gb"))
        targets = {item.get("replacement_id") for item in installed}
        if len(targets) == 1:
            target = next(iter(targets))
            gpu_replacement = next((item["name"].removeprefix("GeForce ")
                                    for item in katalog["gpu"] if item["id"] == target), "")
        if not gpu_replacement:
            gpu_replacement = podobrat_po_rangu(installed, katalog["gpu"], 1.15)

    review = sobrat_otsenki(context, igra, stroki, priznaki, gpu_replacement=gpu_replacement)
    review = utochnit_zameny(context, review, stroki, katalog, plata, ram_kits)
    for category in ("CPU", "GPU", "RAM"):
        item = review[category]
        if item["verdict"] != "upgrade":
            continue
        checks = proverit_sovmestimost(katalog, plata, category, item["candidate"])
        if checks:
            item["compatibility"] = checks
            if category == "RAM":
                kit = next(kit for kit in ram_kits if kit["name"] == item["candidate"])
                if speed := kit.get("speed_mts"):
                    item["specs"] = f"{speed} МТ/с"
        else:
            reason = "Модель платы отсутствует в каталоге." if not plata else "Совместимость по каталогу не подтверждена."
            item.update(verdict="check", candidate="", specs="", confirmed=True,
                        reason=f"{item['reason']} {reason}")
    return review


# На сервере выставляет итог и статусы карточек по измерениям и каталогу.
def itog_zamera(statistics, dlitelnost, review):
    statistics = statistics if isinstance(statistics, dict) else {}
    dlitelnost = dlitelnost if is_number(dlitelnost) else 0
    cards = []
    steps = []
    limits = (
        ("gpu_temp", "Температура видеокарты", "°C", GPU_WARNING,
         "Проверьте вентиляторы и пылевые фильтры, затем повторите тест."),
        ("ram_percent", "Занятость ОЗУ", "%", RAM_WARNING,
         "Закройте лишние приложения в Диспетчере задач и повторите тест."),
    )
    for key, title, unit, porog, advice in limits:
        metric = statistics.get(key, {})
        peak = metric.get("max") if isinstance(metric, dict) else None
        coverage = metric.get("coverage_percent", 100) if isinstance(metric, dict) else 0
        if not is_number(peak):
            message, state = "Нет показаний", "no_data"
        elif peak >= porog:
            message, state = "Требует внимания", "check"
            steps.append(advice)
        elif dlitelnost < WINDOW_SECONDS or not is_number(coverage) or coverage < 50:
            message, state = "Мало замеров", "no_data"
        else:
            message, state = "В норме", "pass"
        value = f"{peak:g} {unit}" if is_number(peak) else "—"
        cards.append([title, value, message, state])

    hidden_purchases = []
    if cards[0][-1] == "check":
        hidden_purchases.append("GPU")
    if cards[1][-1] == "check":
        hidden_purchases.append("CPU")
        if review["GPU"].get("confirmed") and "GPU" not in hidden_purchases:
            hidden_purchases.append("GPU")
    verdicts = {card[-1] for card in cards}
    verdicts.update(item["verdict"] for category, item in review.items()
                    if category not in hidden_purchases and item["verdict"] in ("check", "upgrade"))
    if "upgrade" in verdicts:
        rezultat = ["upgrade", "Есть рекомендация по апгрейду", "#f4a261"]
    elif "check" in verdicts:
        rezultat = ["check", "Есть предупреждение", "#e7cb86"]
    elif "pass" in verdicts:
        rezultat = ["pass", "Измеренные показатели в норме", "#75edaa"]
    else:
        rezultat = ["no_data", "Недостаточно замеров для оценки", "#929298"]
    return {"cards": cards, "steps": steps, "result": rezultat, "hidden_purchases": hidden_purchases}


# Форматирует число для таблицы требований.
def format_chisla(value, unit="", precision=1):
    return (
        f"{value:.{precision}f}{unit}"
        if isinstance(value, (int, float))
        else "Нет данных"
    )


# Разбирает поля требований Steam.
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


# Формирует короткое пояснение к результату сравнения.
def _primechanie_k_trebovaniyu(severity):
    return {
        "pass": "Компонент подходит по требованиям игры.",
        "fail": "Компонент слабее рекомендованного.",
    }.get(severity, "Данных для сравнения недостаточно.")


# Сравнивает ОЗУ и Windows, подготавливает строки CPU и GPU.
def stroki_trebovanii(otchet):
    stored = otchet.get("requirement_comparison")
    if stored is not None:
        return [
            dict(stroka, note=_primechanie_k_trebovaniyu(stroka["severity"]) if stroka["component"] in ("Процессор", "Видеокарта")
                 else stroka.get("note", ""))
            for stroka in stored if stroka["component"] != "Скорость оперативной памяти"
        ]

    hw = otchet["context"]["hardware"]
    requirements = dict(polya_trebovanii(otchet["game"].get("recommended", "")))
    stroki = []
    for category, name in [("CPU", "Процессор"), ("GPU", "Видеокарта")]:
        ours = hw.get(category.lower()) or "Не определён"
        needed = requirements.get(name)
        status = "Недостаточно данных" if needed else "Требования не указаны"
        severity = "unknown"
        note = ("В базе недостаточно данных для сравнения этих моделей." if needed
                else "Steam не указал рекомендуемую модель.")
        stroki.append(
            dict(
                component=name,
                installed=ours,
                required=needed or "Не указано игрой",
                status=status,
                severity=severity,
                source="local",
                note=note,
            )
        )
    needed = trebuemaya_pamyat(otchet["game"].get("recommended", ""))
    ram = hw.get("ram_gb")
    known = ram is not None and needed is not None
    enough = known and ram >= needed - 0.6
    stroki.append(
        dict(
            component="Объём оперативной памяти",
            installed=format_chisla(ram, " ГиБ"),
            required=requirements.get("Оперативная память") or "Не указано игрой",
            status=(
                ("Соответствует" if enough else "Не соответствует")
                if known
                else "Недостаточно данных"
            ),
            severity=("pass" if enough else "fail") if known else "unknown",
            source="local",
            note=(
                f"Требуется {needed:g} ГБ; доступно {ram:g} ГиБ."
                if known
                else "Объём RAM или требование не определены."
            ),
        )
    )
    ours = hw.get("os") or "Не определена"
    needed = requirements.get("Операционная система")
    current_match = re.search(r"windows[- ](7|8(?:\.1)?|10|11)\b", ours, re.I)
    tekushchee = float(current_match.group(1)) if current_match else None
    build = re.search(r"\bwindows-10-10\.0\.(\d+)\b", ours, re.I)
    if build and int(build.group(1)) >= 22000:
        tekushchee = 11
        ours = f"Windows 11 (сборка {build.group(1)})"
    requested = [
        float(v)
        for v in re.findall(r"windows\s*(7|8(?:\.1)?|10|11)\b", needed or "", re.I)
    ]
    known = bool(tekushchee and requested)
    enough = known and tekushchee >= min(requested)
    stroki.append(
        dict(
            component="Операционная система",
            installed=ours,
            required=needed or "Не указано игрой",
            status=(
                ("Соответствует" if enough else "Не соответствует")
                if known
                else "Нужна проверка"
            ),
            severity=("pass" if enough else "fail") if known else "unknown",
            source="local",
            note="Сравнивается версия Windows.",
        )
    )
    return stroki
