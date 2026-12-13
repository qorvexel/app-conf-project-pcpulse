import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app_logging import log, request_context
from settings import settings

app = FastAPI(
    title="Project Name",
    description="Project description",
    version="0.2.0",
    docs_url="/docs" if settings.app_env == "dev" else None,
    redoc_url="/redoc" if settings.app_env == "dev" else None,
    openapi_url="/openapi.json" if settings.app_env == "dev" else None,
)
app.middleware("http")(request_context)

TEAM_NAME = "PCPulse"


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "Hello World"}


@app.get("/health")
def health_check():
    """Проверяет доступность базы данных."""
    try:
        with (
            psycopg.connect(
                settings.database_url,
                connect_timeout=settings.db_connect_timeout,
            ) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute("SELECT 1")
    except psycopg.Error:
        log.warning("database unavailable")
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy", "database": "unavailable"},
        )

    return {"status": "healthy", "database": "ok"}


@app.get("/version")
async def version():
    """Версия приложения и команда-владелец."""
    return {"version": app.version, "team": TEAM_NAME}
