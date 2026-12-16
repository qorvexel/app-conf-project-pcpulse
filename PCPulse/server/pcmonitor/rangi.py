from functools import lru_cache
from unicodedata import normalize
import re

from .baza_dannyh import poluchit_bazu


# Загружает каталог деталей из PostgreSQL.
@lru_cache(maxsize=1)
def detali_kataloga():
    with poluchit_bazu().connect() as db:
        stroki = db.execute("SELECT id, category, name, specs, replacement_id FROM parts ORDER BY id").fetchall()
    return [dict(specs, id=id, category=category, name=name, replacement_id=zamena)
            for id, category, name, specs, zamena in stroki]


# Строит указатель моделей по названиям и вариантам написания.
@lru_cache(maxsize=2)
def ukazatel_modelei(category):
    return {key: part for part in detali_kataloga() if part["category"] == category.lower()
            and (model := part.get("score_key")) for key in (model, *part.get("aliases", []))}


# Считает количество записей CPU и GPU.
def razmer_kataloga():
    return sum(part["category"] in ("cpu", "gpu") for part in detali_kataloga())


CPU_PATTERN = re.compile(r"\b(?:fx[- ]?\d{4}|(?:phenom|athlon)\s+(?:ii\s+)?[a-z0-9]+(?:\s+\d{3,4})?|ryzen\s+[3579]\s+\d{4}[a-z0-9]*)\b", re.I)
GPU_PATTERN = re.compile(
    r"\b(?P<family>rtx|gtx|gt|rx|arc|radeon\s+(?:hd|r[579]|vega)|uhd|iris\s+xe)\s*[- ]?\s*(?P<number>[ab]?\d{2,4})"
    r"(?P<variant>(?:\s*(?:2048sp|ti|super|xtx|xt|gre|m)|\s+d(?:\s+v2)?)*)\b"
    r"(?P<memory>\s*[(]?\s*\d{1,2}\s*(?:gb|гб)\b[)]?)?"
    r"(?P<mobile>\s*[(]?\s*(?:laptop|mobile|notebook|max[- ]?q)\b)?",
    re.I,
)
MOBILE = re.compile(r"\b(?:laptop|mobile|notebook|max[- ]?q|ноутбук\w*)\b", re.I)
AMBIGUOUS_MEMORY = {"gtx 1060", "rtx 3060", "rtx 3080", "rtx 4060 ti", "rtx 5060 ti", "rx 9060 xt"}


# Извлекает известные названия моделей из текста.
def imena_modelei(text, category):
    text = normalize("NFKC", text.replace("™", "").replace("®", "")).casefold()
    if category == "CPU":
        return list(dict.fromkeys(" ".join(match.group().split()) for match in CPU_PATTERN.finditer(text)))
    matches = list(GPU_PATTERN.finditer(text))
    found = []
    for match in matches:
        model = " ".join(match["family"].split()) + " " + match["number"]
        if match["variant"].strip():
            model += " " + " ".join(match["variant"].split())
        if model in AMBIGUOUS_MEMORY:
            capacity = match["memory"]
            gb = int(re.search(r"[0-9]+", capacity).group()) if capacity else None
            if gb:
                model += f" {gb}gb"
        if match["mobile"] or (MOBILE.search(text) and len(matches) == 1):
            model += " laptop"
        found.append(model)
    return list(dict.fromkeys(found))


# Готовит читаемое название найденной модели.
def nazvanie_detali(model):
    if model == "rtx 3060":
        return "RTX 3060 12 GB"
    if model.startswith("ryzen"):
        return "Ryzen " + model[6:].upper()
    return model.upper().replace("GB", " GB").replace("LAPTOP", "Laptop")


FAMILY_PATTERN = re.compile(r"\bryzen\s+[3579]\b", re.I)


# Сравнивает модели по одному числовому рангу.
def sravnit_trebovanie(installed, required, category):
    actual = imena_modelei(installed, category)
    targets = imena_modelei(required, category)
    if len(actual) != 1:
        return None
    if actual[0] in targets:
        return True
    entries = ukazatel_modelei(category)
    tekushchee = entries.get(actual[0], {})
    if not targets:
        families = {" ".join(name.casefold().split()) for name in FAMILY_PATTERN.findall(required)}
        tochki = [part["rank"] for part in entries.values()
                  if "rank" in part and families.intersection(part.get("families", []))]
        return True if tochki and tekushchee.get("rank", 0) >= max(tochki) else None

    outcomes = []
    for model in targets:
        target = entries.get(model, {})
        if "rank" in tekushchee and "rank" in target:
            outcomes.append(tekushchee["rank"] >= target["rank"])
        else:
            outcomes.append(None)
    if True in outcomes:
        return True
    return None if None in outcomes else False
