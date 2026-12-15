from .chtenie_trebovanii import ochistit_tekst
from .setevye_zaprosy import OshibkaAPI, zapros_json

STEAM_API = "https://store.steampowered.com/api/"


# Возвращает ответ Steam из кэша или загружает его заново.
def _zapros_steam(hranilishche, endpoint, params, max_age):
    params = {"l": "english", "cc": "US", **params}
    key = f"steam:{endpoint}:{sorted(params.items())}"
    cached = hranilishche.cached(key, max_age=max_age)
    if isinstance(cached, dict):
        return cached

    try:
        data = zapros_json(STEAM_API + endpoint, params=params, timeout=8)
    except OshibkaAPI as exc:
        raise OshibkaAPI("Steam Store временно недоступен. Проверьте интернет.") from exc
    if not isinstance(data, dict):
        raise OshibkaAPI("Steam Store вернул неожиданный ответ.")
    hranilishche.cache(key, data)
    return data


# Возвращает до десяти результатов поиска по названию.
def naiti_igry(name, hranilishche):
    data = _zapros_steam(hranilishche, "storesearch/", {"term": name}, max_age=1800)
    items = data.get("items")
    if not isinstance(items, list):
        return []
    return [
        {"id": item["id"], "name": item["name"]}
        for item in items
        if isinstance(item, dict)
        and type(item.get("id")) is int
        and isinstance(item.get("name"), str)
        and item.get("type", "app") == "app"
    ][:10]


# Читает минимальные и рекомендуемые требования игры из Steam.
def dannye_igry(game_id, hranilishche):
    data = _zapros_steam(hranilishche, "appdetails", {"appids": game_id}, max_age=21600)
    entry = data.get(str(game_id))
    if not isinstance(entry, dict) or not entry.get("success"):
        raise OshibkaAPI("Не удалось загрузить требования игры из Steam Store.")
    record = entry.get("data")
    if not isinstance(record, dict):
        raise OshibkaAPI("Steam Store вернул неожиданный ответ.")
    requirements = record.get("pc_requirements")
    if not isinstance(requirements, dict):
        requirements = {}
    return {
        "minimum": ochistit_tekst(requirements.get("minimum")),
        "recommended": ochistit_tekst(requirements.get("recommended")),
        "source": f"https://store.steampowered.com/app/{game_id}/",
    }


# Дополняет отчёт требованиями выбранной игры или точного совпадения по названию.
def zagruzit_trebovaniya(igra, game_id, process_name, hranilishche):
    name = igra.get("name", "").strip()
    if not game_id and name and name != process_name and not name.casefold().endswith(".exe"):
        # Убирает различия в регистре, пробелах и товарных знаках для точного поиска.
        def normalizovannoe_nazvanie(title):
            return " ".join(title.casefold().replace("™", "").replace("®", "").split())

        nazvanie = normalizovannoe_nazvanie(name)
        exact_matches = {
            variant["id"]
            for variant in naiti_igry(name, hranilishche)
            if normalizovannoe_nazvanie(variant["name"]) == nazvanie
        }
        game_id = next(iter(exact_matches)) if len(exact_matches) == 1 else None
    return {**igra, **dannye_igry(game_id, hranilishche)} if game_id else igra
