from contextlib import asynccontextmanager
import hmac
import os
from uuid import UUID

from fastapi import FastAPI, HTTPException, Depends, Path as PathParam, Query, Request
from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError
from starlette.concurrency import run_in_threadpool

from pcmonitor import rangi as benchmarks, igry_steam as steam
from pcmonitor.pravila_analiza import (
    proverit_zamery, proverit_sovety_gigachat, sravnit_s_trebovaniyami,
    katalog_komplektuyushchih, itog_zamera, otsenit_komplektuyushchie,
)
from pcmonitor.gigachat import GigaChat, NastroikiGigaChat
from pcmonitor.setevye_zaprosy import OshibkaAPI
from pcmonitor.pokupki import podobrat_pokupki
from pcmonitor.baza_dannyh import poluchit_bazu

# Подготавливает базу данных перед приёмом запросов.
@asynccontextmanager
async def lifespan(_app):
    await run_in_threadpool(poluchit_bazu)
    yield


app = FastAPI(title="PCPulse", version="1.3.20", lifespan=lifespan)
TOKEN = os.getenv("PCPULSE_API_TOKEN", "").strip()
MAX_BODY = 65_536


class Hardware(BaseModel):
    cpu: str | None = None
    gpu: str | None = None
    os: str | None = None
    motherboard: str | None = None
    vram_gb: float | None = Field(None, ge=0, allow_inf_nan=False)
    ram_gb: float | None = Field(None, ge=0, allow_inf_nan=False)
    ram_speed_mhz: float | None = Field(None, ge=0, allow_inf_nan=False)
    ram_speed_source: str | None = None


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    hardware: Hardware
    constraints: dict[str, str] = Field(default_factory=dict)
    game: dict[str, str] = Field(default_factory=dict)
    lookup_steam: bool = False
    steam_id: int | None = Field(default=None, gt=0)
    process_name: str = ""
    statistics: dict[str, dict[str, float]] = Field(default_factory=dict)
    frame_stats: dict[str, str | float | bool | None] = Field(default_factory=dict)
    duration_seconds: float = Field(0, ge=0)
    warnings: list[str] = Field(default_factory=list)
    use_gigachat: bool = False
    gpu_upgrade_requested: bool = False
    review_evidence: dict[str, bool] = Field(default_factory=dict)
    timeline: list[dict[str, JsonValue]] | None = Field(None, max_length=2000)


# Проверяет токен в заголовке, если он задан на сервере.
def proverit_token(zapros):
    if TOKEN and not hmac.compare_digest(zapros.headers.get("x-pcpulse-token", "").encode(), TOKEN.encode()):
        raise HTTPException(401, "Требуется токен сервера PCPulse.")


# Проверяет доступность базы и возвращает версию API и размер каталога.
@app.get("/version")
def version():
    with poluchit_bazu().connect() as db:
        db.execute("SELECT 1")
    return {"version": app.version, "benchmark_models": benchmarks.razmer_kataloga(), "database": "PostgreSQL"}


# Возвращает каталог оборудования после проверки токена.
@app.get("/api/v1/hardware/catalog")
def get_hardware_catalog(zapros: Request):
    proverit_token(zapros)
    return katalog_komplektuyushchih()


# Ищет игры в Steam через серверный кэш.
@app.get("/api/v1/games/search")
def search(zapros: Request, name: str = Query(min_length=1, max_length=150)):
    proverit_token(zapros)
    try:
        return steam.naiti_igry(name, poluchit_bazu())
    except OshibkaAPI as oshibka:
        raise HTTPException(502, str(oshibka)) from None


# Возвращает требования Steam для выбранной игры.
@app.get("/api/v1/games/{game_id}")
def details(zapros: Request, game_id: int = PathParam(gt=0)):
    proverit_token(zapros)
    try:
        return steam.dannye_igry(game_id, poluchit_bazu())
    except OshibkaAPI as oshibka:
        raise HTTPException(502, str(oshibka)) from None


# Уточняет требования игры, оценивает замер и подбирает варианты модернизации.
def proanalizirovat_dannye(data):
    hranilishche = poluchit_bazu()
    igra = data.game
    steam_error = None
    if data.lookup_steam:
        try:
            igra = steam.zagruzit_trebovaniya(igra, data.steam_id, data.process_name, hranilishche)
        except OshibkaAPI as oshibka:
            steam_error = str(oshibka)
    hardware = data.hardware.model_dump(exclude_none=True)
    context = {"hardware": hardware, "constraints": data.constraints}
    stroki = sravnit_s_trebovaniyami(context, igra)
    priznaki = proverit_zamery(data.timeline) if data.timeline is not None else data.review_evidence
    review = otsenit_komplektuyushchie(context, igra, stroki, priznaki)
    gpu = review["GPU"]
    rezultat = {
        "comparison": stroki, "ai": None, "ai_model": None,
        "game": igra, "steam_error": steam_error,
        "configuration_review": review,
        "measurement_result": itog_zamera(data.statistics, data.duration_seconds, review),
        "catalog_models": benchmarks.razmer_kataloga(),
        "gpu_upgrades": [{"component": "GPU", "model": gpu["candidate"], "reason": gpu["reason"]}]
        if data.gpu_upgrade_requested and gpu["verdict"] == "upgrade" and gpu["candidate"] else [],
    }
    if not data.use_gigachat:
        return rezultat
    settings = NastroikiGigaChat.load()
    if not TOKEN or not settings.gigachat_key:
        rezultat["ai_error"] = "На сервере не настроен доступ к GigaChat."
        return rezultat

    facts = {
        "hardware": hardware, "user_constraints": data.constraints,
        "game": igra, "statistics": data.statistics,
        "frame_measurements": data.frame_stats, "duration_seconds": data.duration_seconds,
        "warnings": data.warnings, "deterministic_comparison": stroki,
    }
    try:
        ai = GigaChat(settings).otchet(facts)
        supported_cpu = bool(benchmarks.imena_modelei(hardware.get("cpu", ""), "CPU"))
        zameny = [item for item in ai.get("upgrades", []) if item.get("component") != "CPU"
                    or supported_cpu and benchmarks.imena_modelei(item.get("model", ""), "CPU")]
        if not supported_cpu:
            for key in ("component_reviews", "estimated_comparison"):
                ai[key] = [item for item in ai.get(key, []) if item.get("component") != "CPU"]
        ai["upgrades"] = proverit_sovety_gigachat(context, zameny)
        rezultat.update(ai=ai, ai_model=settings.gigachat_model)
    except OshibkaAPI as oshibka:
        rezultat["ai_error"] = str(oshibka)
    return rezultat


# Ограничивает размер тела запроса и проверяет его структуру.
async def chitat_zapros(zapros, model, max_body):
    payload = bytearray()
    async for chunk in zapros.stream():
        if len(payload) + len(chunk) > max_body:
            raise HTTPException(413, "Объём переданных данных превышает лимит.")
        payload.extend(chunk)
    try:
        return model.model_validate_json(payload)
    except ValidationError:
        raise HTTPException(422, "Неверный формат данных.") from None


# Принимает замер и выносит анализ в рабочий поток.
@app.post("/api/v1/analyze")
async def analyze(zapros: Request):
    proverit_token(zapros)
    data = await chitat_zapros(zapros, AnalysisRequest, 262_144)
    rezultat = await run_in_threadpool(proanalizirovat_dannye, data)
    rezultat["purchase_options"] = podobrat_pokupki(
        rezultat["configuration_review"], rezultat["measurement_result"],
        rezultat["ai"], data.constraints.get("budget"),
    )
    return rezultat


# Проверяет токен и определяет владельца по идентификатору установки.
def installation(zapros: Request):
    if not TOKEN:
        raise HTTPException(503, "Задайте PCPULSE_API_TOKEN на сервере.")
    proverit_token(zapros)
    try:
        return UUID(zapros.headers.get("x-pcpulse-installation", "")).hex
    except ValueError:
        raise HTTPException(400, "Некорректный идентификатор установки.") from None


class SavedReport(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    started: float = Field(ge=0)
    report: dict[str, JsonValue]
    samples: list[dict[str, JsonValue]] = Field(default_factory=list)


class ProfileUpdate(BaseModel):
    changes: dict[str, str] = Field(default_factory=dict)
    hardware: dict[str, JsonValue] | None = None


# Возвращает страницу истории отчётов установки.
@app.get("/api/v1/reports")
def history(owner: str = Depends(installation), limit: int = Query(50, ge=1, le=100),
            offset: int = Query(0, ge=0)):
    return poluchit_bazu().history(owner, limit, offset)


# Обновляет оценки компонентов и варианты покупки в отчёте.
def dopolnit_otchet(otchet, hardware):
    context = {**otchet["context"], "hardware": hardware}
    igra = otchet["game"]
    stroki = sravnit_s_trebovaniyami(context, igra)
    otchet["requirement_comparison"] = stroki
    otchet["configuration_review"] = otsenit_komplektuyushchie(
        context, igra, stroki, proverit_zamery(otchet.get("timeline") or [])
    )
    otchet["measurement_result"] = itog_zamera(
        otchet.get("statistics") or {}, otchet.get("duration_seconds") or 0, otchet["configuration_review"]
    )
    if isinstance(otchet.get("ai"), dict) and isinstance(otchet["ai"].get("upgrades"), list):
        otchet["ai"]["upgrades"] = proverit_sovety_gigachat(context, otchet["ai"]["upgrades"])
    constraints = context.get("constraints") or {}
    ai = otchet.get("ai")
    otchet["purchase_options"] = podobrat_pokupki(
        otchet["configuration_review"], otchet["measurement_result"],
        ai if isinstance(ai, dict) else None,
        constraints.get("budget") if isinstance(constraints, dict) else None,
    )


# Загружает отчёт и пересчитывает оценки, если сохранились данные оборудования.
@app.get("/api/v1/reports/{sid}")
def get_report(sid: UUID, owner: str = Depends(installation)):
    otchet = poluchit_bazu().otchet(owner, sid.hex)
    if otchet is None:
        raise HTTPException(404, "Отчёт не найден.")
    igra = otchet.get("game")
    context = otchet.get("context")
    if isinstance(igra, dict) and isinstance(igra.get("recommended") or "", str) and isinstance(context, dict):
        try:
            hardware = Hardware.model_validate(context.get("hardware")).model_dump(exclude_none=True)
        except ValidationError:
            return otchet
        dopolnit_otchet(otchet, hardware)
    return otchet


# Проверяет структуру отчёта и сохраняет его для текущей установки.
@app.put("/api/v1/reports/{sid}")
async def put_report(sid: UUID, zapros: Request, owner: str = Depends(installation)):
    data = await chitat_zapros(zapros, SavedReport, 8 * 1024 * 1024)
    otchet = data.report
    igra = otchet.get("game")
    context = otchet.get("context")
    if (not isinstance(igra, dict) or not isinstance(igra.get("name"), str)
        or not isinstance(context, dict) or not isinstance(context.get("hardware"), dict)
        or not isinstance(otchet.get("statistics"), dict)
        or type(otchet.get("duration_seconds")) not in (float, int)):
        raise HTTPException(422, "В отчёте отсутствуют обязательные поля.")
    try:
        hardware = Hardware.model_validate(context["hardware"]).model_dump(exclude_none=True)
    except ValidationError:
        raise HTTPException(422, "Неверная конфигурация ПК в отчёте.") from None
    if not isinstance(igra.get("recommended") or "", str):
        raise HTTPException(422, "Неверный формат рекомендуемых требований.")
    otchet.pop("html_path", None)

    # Обновляет оценки и записывает отчёт в рабочем потоке.
    def save():
        database = poluchit_bazu()
        dopolnit_otchet(otchet, hardware)
        database.sohranit_otchet(owner, sid.hex, data.started, otchet, data.samples)

    await run_in_threadpool(save)
    return {"saved": True}


# Возвращает настройки установки без устаревшего поля темы.
@app.get("/api/v1/profile")
def profile(owner: str = Depends(installation)):
    profile = poluchit_bazu().profile(owner)
    profile.pop("theme", None)
    return profile


# Сохраняет разрешённые поля настроек установки.
@app.patch("/api/v1/profile")
async def update_profile(zapros: Request, owner: str = Depends(installation)):
    data = await chitat_zapros(zapros, ProfileUpdate, MAX_BODY)
    changes = {key: value for key, value in data.changes.items() if key in ("case", "psu", "budget")}
    await run_in_threadpool(lambda: poluchit_bazu().sohranit_profil(owner, changes, data.hardware))
    return {"saved": True}
