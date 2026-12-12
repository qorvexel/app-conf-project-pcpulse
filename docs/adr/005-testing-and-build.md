# ADR 005: Тестирование и сборка

## Статус

Предложено. Подготовлено на практике №6 по ситуации C:
предварительного ADR с воркшопа не было.
Принятие — после завершения документа и ревью.

## Дата

2026-12-12.

## Участники принятия решения

Предложение подготовил Судец-Ребров Арсений, qorvexel.
Ревью сокомандника n1ftyz ещё не выполнено.

## Контекст

После практики №5 PCPulse содержит FastAPI API с маршрутами
/, /version и /health, PostgreSQL 16, обязательные настройки
и CI с lint/secrets.

Нужно проверять API и миграции на настоящей тестовой PostgreSQL,
собирать образ после успешных проверок и публиковать его после
слияния в main. Рабочую БД для тестов не используем.

## Рассмотренные варианты

Сравнение вариантов по материалам воркшопа №6 — ДЗ 1.
Фактически реализован вариант B: сервис-контейнер PostgreSQL
в CI и одноразовый контейнер при локальном запуске.

## Решение

### 1. Тестовая база

В CI job test использует сервис-контейнер postgres:16.
Локально запускается отдельный одноразовый postgres:16
с портом только на 127.0.0.1.

Тесты не должны обращаться к рабочей БД.

### 2. Миграции

Схему создаёт Alembic: перед pytest выполняется
uv run alembic upgrade head. create_all не используется.

Первая миграция 967bbe1da723 создаёт reports:
id — целочисленный первичный ключ;
title — VARCHAR(255), обязательное поле.

Адрес берётся из settings.database_url. Для SQLAlchemy
migrations/env.py явно выбирает драйвер postgresql+psycopg.
Пароль в alembic.ini не записывается.

### 3. Тесты и покрытие

Используются pytest, pytest-cov и httpx2.
Покрытие считается по коду приложения; tests, migrations,
venv и .venv исключены.

Первый CI на 915c65b: 5 passed in 0.64s;
TOTAL 32 0 100% — измерено.
Это покрытие строк main.py и settings.py,
а не доказательство полноты всех сценариев.

В CI выводится отчёт без --cov-fail-under.
Требование не менее 60% проверяется по отчёту.

### 4. Порядок проверок и сборка

test зависит от lint.
build зависит от lint, secrets и test.
publish зависит от build и запускается только при push в main.

Образ собирается один раз в build.
После push main он сохраняется в image.tar и передаётся
артефактом в publish. В publish образ загружается,
тегируется и отправляется в реестр без повторной сборки.

Первый CI:
test — 32 секунды, измерено;
build — 22 секунды, измерено.
Это длительности целых job по started_at/completed_at,
а не отдельных команд.

Источник:
https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/49001482665

lint, secrets, test и build обязательны в protect-main.
publish обязательной проверкой не является.

### 5. Публикация

Реестр — GitHub Container Registry.
Имя — ghcr.io/qorvexel/app-conf-project-pcpulse.
Тег — sha-<полный SHA коммита main>.

Право packages: write получает только publish.
Отдельный пользовательский токен не нужен:
используется GITHUB_TOKEN.

На PR publish пропускается.
Успешная публикация после merge пока не подтверждена.

### 6. Как запустить тесты локально

Нужны uv и Docker с PostgreSQL 16.
Сначала выполнить uv sync --locked.

Ниже приведён запуск отдельной тестовой БД.
Пароль postgres относится только к одноразовому контейнеру.
В адресе вместо <пароль> подставить postgres.
Если имя контейнера или порт заняты, выбрать другие
и согласованно заменить их во всех командах.

#### Windows PowerShell

```powershell
docker run -d --name pcpulse-p6-test -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:55432:5432 postgres:16
```

Дождаться accepting connections, повторяя:

```powershell
docker exec pcpulse-p6-test pg_isready -h 127.0.0.1 -U postgres
```

```powershell
$env:DATABASE_URL = "postgresql://postgres:<пароль>@127.0.0.1:55432/postgres"
py -m uv run alembic upgrade head
py -m uv run pytest --cov --cov-report=term-missing
```

После проверки удалить только этот тестовый контейнер и его том:

```powershell
docker rm -fv pcpulse-p6-test
Remove-Item Env:DATABASE_URL
```

#### Bash

```bash
docker run -d --name pcpulse-p6-test -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:55432:5432 postgres:16
```

Дождаться accepting connections:

```bash
docker exec pcpulse-p6-test pg_isready -h 127.0.0.1 -U postgres
```

Заменить <пароль> до выполнения:

```bash
export DATABASE_URL="postgresql://postgres:<пароль>@127.0.0.1:55432/postgres"
uv run alembic upgrade head
uv run pytest --cov --cov-report=term-missing
docker rm -fv pcpulse-p6-test
unset DATABASE_URL
```

Без Docker можно использовать отдельную доступную PostgreSQL 16.
Без доступной БД положительный health и миграции не проверяются.
Генерация SQL без подключения:

```powershell
$env:DATABASE_URL = "postgresql://127.0.0.1:1/postgres"
py -m uv run alembic upgrade head --sql
Remove-Item Env:DATABASE_URL
```

Без DATABASE_URL импорт Settings должен завершаться ошибкой.
Значение по умолчанию ради тестов не добавляем.

## Обоснование

Вариант B соответствует требованию курса о сервис-контейнере
PostgreSQL и проверяет миграции на настоящей БД.
Зависимость build от всех проверок предотвращает сборку
после их отказа. Передача артефакта исключает повторную
сборку другого образа при публикации.

Полное сравнение вариантов — ДЗ 1.

## Последствия

SQLAlchemy 2.1.10 и Alembic 1.20.1 находятся в основных
зависимостях; pytest, pytest-cov и httpx2 — в dev.
Версии зафиксированы в uv.lock.

Локально Арсений подтвердил upgrade, повторный upgrade,
downgrade -1 и новый upgrade; после этого 5 тестов прошли.
С недоступной БД ожидаемо получены 2 failed и 3 passed.

Первый CI: lint/secrets/test/build успешны,
publish пропущен по условию PR.
Красных job в первом прогоне не было.
pre-commit не изменялся.

Реализованный workflow соответствует решению выше.
Миграции при старте Compose, дополнительные сценарии
тест-плана и публикация после merge ещё предстоят.

## Риски

Ошибка DATABASE_URL может остановить миграции и тесты.
Проверяем адрес, порт и готовность отдельной БД.

100% покрытия строк не заменяет проверки разных окружений
и ошибок конфигурации.

Полная таблица рисков — ДЗ 1.

## Связь с другими ADR

ADR 001 — GitHub Flow и защита main.
ADR 002 — uv и lock.
ADR 003 — настройки, окружения и секреты.
ADR 004 — CI; ADR 005 уточняет порядок test/build,
передачу образа и публикацию с SHA-тегом.

## Источники

- Методичка практики №6.
- Материалы воркшопа №6.
- CI: https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/49001482665
- PR: https://github.com/qorvexel/app-conf-project-pcpulse/pull/19

## История изменений

| Дата | Статус | Изменение | Автор |
|---|---|---|---|
| 2026-12-12 | Предложено | Добавлены решение по фактической реализации, измеренные результаты первого CI и базовый тест-план | Судец-Ребров Арсений, qorvexel |

## Приложение А. Тест-план

| Поведение | Что проверяем | Нужна БД | Job / тест |
|---|---|---|---|
| GET / | 200 и Hello World | Нет | test / test_root |
| GET /version | 200, версия API и PCPulse | Нет | test / test_version |
| GET /health, БД доступна | 200, healthy/database=ok | Да | test / test_health_ok |
| GET /health, БД недоступна | 503, unhealthy/database=unavailable | Нет | test / test_health_database_unavailable |
| Миграции применились | Есть alembic_version и reports | Да | test / test_migrations_applied |
| Нет DATABASE_URL | Отказ старта | Нет | ДЗ 3 |
| APP_ENV=prod | Документация отключена | Нет | ДЗ 3 |
| Недопустимые настройки | Отказ старта без раскрытия значений | Нет | ДЗ 3 |

## Приложение Б. Разметка workflow

ДЗ 1.

## Приложение В. Внешнее ревью

Ещё не выполнено для ADR 005. ДЗ 1.

## Приложение Г. Ответы на ревью

Заполняется после фактического ревью. ДЗ 1.
