from functools import lru_cache
from pathlib import Path
import time

import psycopg
from psycopg.types.json import Jsonb
from sqlalchemy.engine import make_url

from settings import settings
ROOT = Path(__file__).resolve().parents[1]


class BazaDannyh:
    # Не создаем таблицы при старте. Схему создает Alembic.
    def connect(self):
        dsn = make_url(settings.database_url).set(drivername="postgresql")
        return psycopg.connect(
            dsn.render_as_string(hide_password=False),
            connect_timeout=settings.db_connect_timeout,
            client_encoding="UTF8",
            options="-c search_path=desktop",
        )

    # Добавляет отчёт и замеры в историю, пропуская повторную отправку того же сеанса.
    def sohranit_otchet(self, installation, sid, started, otchet, zamery):
        with self.connect() as baza:
            baza.execute(
                """INSERT INTO reports VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (installation, id) DO NOTHING""",
                (installation, sid, started, otchet["game"]["name"], Jsonb(otchet), Jsonb(zamery)),
            )

    # Читает страницу истории выбранной установки.
    def history(self, installation, limit, offset):
        with self.connect() as db:
            stroki = db.execute(
                """SELECT id, started, title FROM reports WHERE installation=%s
                   AND (report->'demo' IS DISTINCT FROM 'true'::jsonb OR report->>'demo_set' = 'basic')
                   ORDER BY started DESC, id DESC LIMIT %s OFFSET %s""",
                (installation, limit, offset),
            ).fetchall()
        return [{"id": sid, "started": started, "context": {"game_name": title}}
                for sid, started, title in stroki]

    # Ищет полный отчёт по идентификатору сеанса и установки.
    def otchet(self, installation, sid):
        with self.connect() as db:
            stroka = db.execute(
                "SELECT report FROM reports WHERE installation=%s AND id=%s", (installation, sid)
            ).fetchone()
        return stroka[0] if stroka else None

    # Читает сохранённые настройки установки.
    def profile(self, installation):
        with self.connect() as db:
            stroka = db.execute("SELECT settings FROM profiles WHERE installation=%s", (installation,)).fetchone()
        return stroka[0] if stroka else {}

    # Объединяет новые настройки с сохранёнными и обновляет сведения о ПК при наличии.
    def sohranit_profil(self, installation, changes, hardware):
        snapshot = Jsonb(hardware) if hardware is not None else None
        with self.connect() as db:
            db.execute(
                """INSERT INTO profiles VALUES (%s, %s, COALESCE(%s, '{}'::jsonb))
                   ON CONFLICT (installation) DO UPDATE
                   SET settings = profiles.settings || excluded.settings,
                       hardware = COALESCE(%s, profiles.hardware)""",
                (installation, Jsonb(changes), snapshot, snapshot),
            )

    # Возвращает данные кэша, если они ещё не устарели.
    def cached(self, key, max_age=86400):
        with self.connect() as db:
            stroka = db.execute("SELECT saved,payload FROM cache WHERE key=%s", (key,)).fetchone()
        return stroka[1] if stroka and time.time() - stroka[0] < max_age else None

    # Добавляет или обновляет запись кэша с текущим временем.
    def cache(self, key, payload):
        with self.connect() as db:
            db.execute(
                """INSERT INTO cache VALUES (%s, %s, %s)
                   ON CONFLICT (key) DO UPDATE SET saved=excluded.saved, payload=excluded.payload""",
                (key, time.time(), Jsonb(payload)),
            )


# Возвращает общий объект доступа к PostgreSQL.
@lru_cache(maxsize=1)
def poluchit_bazu():
    return BazaDannyh()
