from urllib.parse import quote

from .byudzhet_gigachat import TIERS, WEIGHTS, byudzhet_v_rublyah


# Собирает готовые карточки из проверенных вариантов подбора.
def podobrat_pokupki(review, measurement, ai, budget):
    blocked = measurement["hidden_purchases"]
    allowed = {
        category: item for category, item in review.items()
        if item["verdict"] == "upgrade" and item.get("candidate")
        and item.get("compatibility") and category not in blocked
    }
    options = [
        {"component": category, "model": item["candidate"],
         "reason": item["reason"], "specs": item.get("specs", ""),
         "compatibility": item["compatibility"]}
        for category, item in allowed.items()
    ]
    for option in (ai or {}).get("upgrades") or []:
        tekushchee = allowed.get(option["component"])
        if tekushchee and option.get("compatibility"):
            options.append({
                **option, "reason": tekushchee["reason"],
                "specs": tekushchee.get("specs", "") if option["component"] == "RAM" else option.get("specs", ""),
            })
    return podgotovit_zameny(options, budget)


# Формирует ссылки на поиск конкретной модели.
def ssylki_na_magaziny(model):
    return [
        {
            "title": label + " — поиск",
            "url": base + quote(model),
            "source": "Ссылка на поиск, не карточка товара",
            "price": None,
        }
        for label, base in [
            ("Ozon", "https://www.ozon.ru/search/?text="),
            ("Яндекс Маркет", "https://market.yandex.ru/search?text="),
            ("DNS", "https://www.dns-shop.ru/search/?q="),
            ("Ситилинк", "https://www.citilink.ru/search/?text="),
        ]
    ]


# Убирает повторы и добавляет ссылки и долю бюджета.
def podgotovit_zameny(stroki, budget=None):
    rezultat = []
    seen = set()
    for stroka in stroki:
        category = stroka.get("component")
        if category not in WEIGHTS:
            continue
        model = str(stroka.get("model") or "").strip()
        if not model:
            continue
        identity = (category, model.casefold())
        if identity in seen:
            continue
        seen.add(identity)
        candidate = dict(stroka, model=model)
        tier = stroka.get("tier")
        candidate["tier"] = tier if tier in TIERS else None
        query = model
        if category == "RAM" and stroka.get("specs"):
            query = f"{model} {stroka['specs']}"
        candidate["shopping"] = {
            "mode": "search_links",
            "items": ssylki_na_magaziny(query),
            "note": "Поиск одной модели. Актуальные цена, наличие и совместимость проверяются в магазине.",
        }
        rezultat.append(candidate)
    total = byudzhet_v_rublyah(budget)
    categories = list(dict.fromkeys(stroka["component"] for stroka in rezultat))
    weight = sum(WEIGHTS[c] for c in categories)
    allocations = {}
    left = total or 0
    for index, category in enumerate(categories):
        amount = (
            left
            if index == len(categories) - 1
            else (total or 0) * WEIGHTS[category] // weight
        )
        allocations[category] = amount
        left -= amount
    for candidate in rezultat:
        cap = allocations.get(candidate["component"], 0)
        fraction = {"economy": 40, "balanced": 70, "performance": 100}.get(
            candidate["tier"], 100
        )
        candidate["budget_limit_rub"] = cap * fraction // 100 if cap else None
    order = list(TIERS) + [None]
    return sorted(
        rezultat,
        key=lambda stroka: (categories.index(stroka["component"]), order.index(stroka["tier"])),
    )
