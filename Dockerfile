ARG PYTHON_VERSION=3.11

FROM python:${PYTHON_VERSION}-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.14 /uv /bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN UV_HTTP_CONNECT_TIMEOUT=60 UV_HTTP_TIMEOUT=120 UV_HTTP_RETRIES=5 UV_CONCURRENT_DOWNLOADS=1 uv sync --locked --no-dev --no-install-project

FROM python:${PYTHON_VERSION}-slim

RUN useradd --create-home appuser && mkdir -p /var/log/pcpulse && chown appuser:appuser /var/log/pcpulse

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY . .

ENV PATH="/app/.venv/bin:$PATH"

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=4)"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
