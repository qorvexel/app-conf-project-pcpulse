from fastapi import Request
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from mvp import bearer, current_user, database_engine
from settings import settings


async def tekushchii_polzovatel(zapros: Request) -> str:
    credentials = await bearer(zapros)
    # Синхронный PostgreSQL-запрос выполняется вне цикла ASGI.
    return await run_in_threadpool(_owner, zapros, credentials)


def _owner(zapros, credentials) -> str:
    with Session(database_engine(settings.database_url)) as db:
        return f"repo_user_{current_user(zapros, db, credentials).id}"
