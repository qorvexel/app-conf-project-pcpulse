from importlib import import_module
from typing import Any

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app_logging import log, request_context
from mvp import router
from settings import settings


class PCPulseAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        schema = super().openapi()
        report = {
            "title": "Game session",
            "cpu_percent": 40,
            "gpu_percent": 80,
            "ram_percent": 50,
            "fps": 60,
            "duration_seconds": 120,
        }
        credentials = {"username": "example_user", "password": "example-passphrase"}
        user = {"id": 1, "username": "example_user"}
        saved = {**report, "id": 1, "user_id": 1}
        examples = {
            "/": {"message": "Hello World"},
            "/health": {"status": "healthy", "database": "ok"},
            "/version": {"version": self.version, "team": "PCPulse"},
            "/auth/register": user,
            "/auth/login": {
                "access_token": "TOKEN_FROM_LOGIN",
                "token_type": "bearer",
                "expires_in": 86400,
            },
            "/auth/me": user,
            "/api/v1/reports": saved,
            "/api/v1/reports/{report_id}": saved,
        }
        for path, operations in schema["paths"].items():
            for method, operation in operations.items():
                responses = operation["responses"]
                if "422" in responses:
                    responses["400"] = responses.pop("422")
                body = operation.get("requestBody")
                if body:
                    body["content"]["application/json"]["example"] = (
                        credentials if path.startswith("/auth/") else report
                    )
                for status, response in responses.items():
                    media = response.get("content", {}).get("application/json")
                    if media is None:
                        continue
                    if status.startswith("2"):
                        example = examples.get(path)
                        if path == "/api/v1/reports" and method == "get":
                            example = {
                                "items": [saved],
                                "total": 1,
                                "limit": 20,
                                "offset": 0,
                            }
                        media["example"] = example
                    elif status == "400":
                        media["example"] = {
                            "detail": [
                                {
                                    "loc": ["body", "title"],
                                    "msg": "Field required",
                                    "type": "missing",
                                }
                            ]
                        }
                    elif status == "503":
                        media["example"] = {
                            "status": "unhealthy",
                            "database": "unavailable",
                        }
        return schema


app = PCPulseAPI(
    title="PCPulse",
    description="Authenticated PC monitoring reports",
    version="0.3.0",
    docs_url="/docs" if settings.app_env == "dev" else None,
    redoc_url="/redoc" if settings.app_env == "dev" else None,
    openapi_url="/openapi.json" if settings.app_env == "dev" else None,
)
app.middleware("http")(request_context)
app.include_router(router)
app.mount("/desktop", import_module("PCPulse.server.prilozhenie_servera").app)

TEAM_NAME = "PCPulse"


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "Hello World"}


@app.get("/health", responses={503: {"description": "Database unavailable"}})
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


@app.exception_handler(RequestValidationError)
async def validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return field errors without echoing credentials or request bodies."""
    errors = [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=400, content={"detail": errors})
