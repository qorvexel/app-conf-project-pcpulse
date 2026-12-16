"""Structured request logging with optional persistent file output."""

import logging
import re
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from persistent_logging import configure_file_logger
from settings import settings

REQUEST_ID_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")

if settings.log_file is not None:
    configure_file_logger(settings.log_file, settings.log_level)

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(ensure_ascii=False),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        logging.getLevelNamesMapping()[settings.log_level]
    ),
    logger_factory=(
        structlog.stdlib.LoggerFactory()
        if settings.log_file is not None
        else structlog.PrintLoggerFactory()
    ),
)
log = structlog.get_logger("pcpulse")


async def request_context(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    incoming = request.headers.get("x-request-id", "")
    request_id = incoming if REQUEST_ID_RE.fullmatch(incoming) else uuid.uuid4().hex
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(
        request_id=request_id,
        method=request.method,
        path=request.url.path,
    )

    try:
        response = await call_next(request)
    except Exception:
        log.exception("request failed", user_id=getattr(request.state, "user_id", None))
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal Server Error"},
        )

    response.headers["X-Request-ID"] = request_id
    log.info(
        "request finished",
        status=response.status_code,
        user_id=getattr(request.state, "user_id", None),
    )
    return response
