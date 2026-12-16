> Серверный MVP 0.3.0: регистрация/вход и полный CRUD отчетов замеров. [Карта требований, запуск, приемка и порядок обновления](docs/mvp-defense.md). [ADR 007](docs/adr/007-authenticated-report-mvp.md).
>
> Полные исходники приложения из архива пользователя находятся в [PCPulse/](PCPulse/). Старый Windows-клиент пока не подключен к новой авторизации; покрытие серверного API не является покрытием этой программы. Исторические результаты ниже относятся к указанным в них SHA, а не автоматически к новому MVP.

# PCPulse

PCPulse задуман для пользователей, которые оценивают производительность ПК и игр: сбор показателей, анализ замеров и история отчетов. Корневой API реализует регистрацию/вход и полный CRUD отчетов замеров, БД, тесты, контейнеризацию и публикацию образов. Полные исходники Windows-мониторинга и оверлея сохранены в PCPulse/, но их интеграция с новой авторизацией еще не выполнена. Данные API можно отправлять через Swagger или HTTP; автоматический сбор датчиков этим сервером не заявляется.

## Команда

- qorvexel — тимлид, Tech Lead.
- n1ftyz — разработчик.

## Стек технологий

- Python 3.11
- FastAPI
- PostgreSQL
- Docker
- GitHub Actions

## Статус

Проект в разработке.

[Состояние приёмки, выполненные проверки и открытые задачи](docs/review-readiness.md).

## Установка и запуск

### Запуск через Docker Compose

Нужно: Docker Engine с Docker Compose или Docker Desktop; свободный порт 8000. В образе используется Python 3.11, устанавливать Python на хосте для этого запуска не требуется.

Клонируйте репозиторий и перейдите в его папку. Для проверки основной ветки используйте актуальный `main`; для открытого PR переключитесь на его фактическую ветку и запишите SHA.

1. Скопируйте `.env.example` в `.env`: `cp .env.example .env` (PowerShell: `Copy-Item .env.example .env`). Задайте свой `POSTGRES_PASSWORD` из латинских букв и цифр. Если 8000 занят, измените `APP_PORT` в `.env`, например на 8001.
2. Проверьте конфигурацию: `docker compose config --quiet`. Успешная проверка не выводит текст.
3. Запустите стек: `docker compose up --build`. Дождитесь `Application startup complete.`; первая инициализация БД может занять до двух минут. Для запуска в фоне добавьте `-d`.
4. Во втором терминале проверьте `docker compose ps`: оба сервиса db и app должны получить healthy; для app подождите 10–60 секунд.
5. Выполните `curl -i http://localhost:8000/health` (PowerShell: `curl.exe -i http://localhost:8000/health`). Ожидается HTTP 200 и `{"status":"healthy","database":"ok"}`. При другом `APP_PORT` замените порт в адресе.

Swagger UI: http://localhost:8000/docs. База доступна приложению по адресу `db:5432`, порт БД на хост не публикуется.

Остановка: `docker compose down` сохраняет данные в томе `pgdata`. Команда `docker compose down -v` удаляет том вместе с данными; используйте её для чистого тестового старта, затем выполните `docker compose up --build`.

Проверка отказа БД: `docker compose stop db`, затем запрос `/health` — HTTP 503 и `{"status":"unhealthy","database":"unavailable"}`. После `docker compose start db` и ожидания готовности БД `/health` снова отвечает 200 без перезапуска приложения.

### Локальная разработка

Нужны Python 3.11, установленный uv и доступная PostgreSQL. Выполните `uv sync --locked`, задайте `DATABASE_URL` для своей БД примените `uv run alembic upgrade head` и запустите `uv run uvicorn main:app --reload`. Без доступной БД `/health` возвращает 503. При локальном запуске .env читается приложением, окружение имеет приоритет. Если DATABASE_URL отсутствует или пуст, приложение не запускается: ошибка валидации database_url. Адрес db доступен только внутри Compose; для локального запуска нужна отдельная доступная БД.

Зависимости описаны в `pyproject.toml` и зафиксированы в `uv.lock`. После их изменения обновляйте и коммитьте оба файла.

### Окружения и настройки

Настройки приложения находятся в settings.py. DATABASE_URL — обязательная непустая строка без умолчания; APP_ENV — dev или prod, умолчание dev; DB_CONNECT_TIMEOUT — целое число от 1 до 30 секунд включительно, умолчание 3. Значения вне диапазона отклоняются при старте с ошибкой валидации db_connect_timeout. POSTGRES_PASSWORD и APP_PORT читает Compose. DB_CONNECT_TIMEOUT в Compose не передаётся: действует умолчание, закомментированный пример относится к локальному запуску.

В PowerShell переключение без пересборки:

```powershell
$env:APP_ENV = "prod"
docker compose up -d
curl.exe -s -o NUL -w "%{http_code}" http://localhost:8000/docs
```

Ожидается 404. /redoc и /openapi.json также возвращают 404, /health с доступной БД — 200. Вернуть dev:

```powershell
$env:APP_ENV = "dev"
docker compose up -d
```

В bash используйте `APP_ENV=prod docker compose up -d`. В .env.example по умолчанию APP_ENV=dev. При изменении APP_PORT заменяйте порт во всех URL.

Реальные секреты хранятся вне Git: локально — в .env, на VPS — в deploy/.env с правами 600 и владельцем pcpulse. Публичный prod развёрнут; подтверждения и ограничения приведены ниже. .env и .env.* исключены из Git и Docker-контекста, кроме .env.example. Вывод docker compose config без --quiet может содержать пароль.

### Проверки перед коммитом

Нужны uv и работающий Docker. Установите pre-commit отдельно от зависимостей проекта:

```bash
uv tool install pre-commit
docker pull zricethezav/gitleaks:v8.28.0
pre-commit install
pre-commit run --all-files
```

На Windows при отсутствии команд в PATH используйте `py -m uv` вместо uv и `py -m uv tool run pre-commit` вместо pre-commit.

Хуки проверяют размер файлов, маркеры конфликтов, YAML, приватные ключи, перевод строки в конце и секреты. Gitleaks 8.28.0 проверяет staged-изменения при коммите с --redact. При run --all-files его --staged не заменяет проверку истории. Полная проверка в PowerShell:

```powershell
docker run --rm -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo -v "${PWD}:/repo:ro" zricethezav/gitleaks:v8.28.0 git /repo --redact --no-banner --no-color -v
```

Не обходите хук через --no-verify. Для пробы используется только неработающий фиктивный ключ: хук должен отклонить коммит, после чего тестовый файл убирается из индекса и удаляется.

### Образ приложения

Dockerfile использует Python 3.11-slim в двух стадиях. В builder установлен uv 0.13.14; в финальную стадию переносится .venv, приложение работает от appuser без uv. HEALTHCHECK обращается к /health каждые 10 секунд: при недоступной БД статус меняется на unhealthy, после восстановления — healthy. Автоматический перезапуск при unhealthy не настроен.

Из-за тайм-аутов PyPI для uv sync заданы connect timeout 60 с, read timeout 120 с, 5 повторов и одна одновременная загрузка. Проверка TLS включена.

Замеры: [issue №11](https://github.com/qorvexel/app-conf-project-pcpulse/issues/11). Версия API задаётся в main.py через FastAPI(version=...), /version возвращает app.version; поле version в pyproject.toml приложением не используется.

## API

| Метод и путь | Ответ | Назначение |
|---|---|---|
| `GET /` | `{"message": "Hello World"}` | Проверка, что приложение отвечает |
| `GET /health` | `{"status":"healthy","database":"ok"}` (200); `{"status":"unhealthy","database":"unavailable"}` (503) | Проверка подключения к БД; без DATABASE_URL приложение не запускается |
| `GET /version` | `{"version":"0.3.0","team":"PCPulse"}` | Версия приложения и команда |
| `GET /docs` | Страница Swagger UI | В dev — Swagger UI (200), в prod — 404 |
| `POST /auth/register` | 201: id, username; 409: занято; 422: валидация | JSON username/password, пароль от 10 символов |
| `POST /auth/login` | 200: access_token, token_type, expires_in; 401: неверные данные | Токен действует 24 часа |
| `GET /auth/me`, `POST /auth/logout` | 200: пользователь; 204: выход; 401: нет сессии | Authorization: Bearer TOKEN |
| `POST /api/v1/reports` | 201: отчет; 401/409/422 | Создание, имя уникально для владельца |
| `GET /api/v1/reports?limit=20&offset=0` | 200: items, total, limit, offset; 401/422 | Список только своих отчетов |
| `GET /api/v1/reports/{id}` | 200: отчет; 401/404/422 | Чужой и отсутствующий id дают 404 |
| `PUT /api/v1/reports/{id}` | 200: обновленный отчет; 401/404/409/422 | Полная замена полей |
| `DELETE /api/v1/reports/{id}` | 204 без тела; 401/404/422 | Удаление своего отчета |

Пример тела отчета: `{"title":"Game session","cpu_percent":40,"gpu_percent":80,"ram_percent":50,"fps":60,"duration_seconds":120}`. CPU/GPU/RAM целые 0–100, FPS необязателен (0–10000), длительность 0–604800 секунд. В dev откройте Swagger, зарегистрируйтесь, выполните login и вставьте access_token в **Authorize**, затем выполните CRUD. Токен и пароль в отчет/скриншот не включать. Отказавшие запросы возвращают JSON с detail, запросы имеют X-Request-ID. Неожиданная ошибка дает 500 без внутренних данных.


## Предметная область

- **Основная сущность:** отчёт замера производительности ПК с показателями CPU, RAM, GPU и FPS.
- **Пользователи:** владельцы компьютеров и игроки, которые анализируют производительность и просматривают историю замеров.
- **Реализованные эндпоинты (вход обязателен):**
  - создание отчёта — `POST /api/v1/reports`
  - список отчётов — `GET /api/v1/reports`
  - один отчёт — `GET /api/v1/reports/{id}`
  - изменение отчёта — `PUT /api/v1/reports/{id}`
  - удаление отчёта — `DELETE /api/v1/reports/{id}`

## Выгрузка OpenAPI

[Сохранённая схема OpenAPI](docs/openapi.json) сформирована из app.openapi(). Это снимок API; после изменения маршрутов или моделей его нужно обновить.

[Swagger UI локального dev-запуска](http://localhost:8000/docs) доступен при APP_ENV=dev. Если порт изменён, используй свой порт.

В prod маршруты /docs, /redoc и /openapi.json отключены и возвращают 404. Публикация файла схемы в репозитории сохраняет доступ к описанию API без включения этих маршрутов на сервере.

## Продакшн и практика №7

Публичный сервис: https://48-102-160-127.sslip.io, health: https://48-102-160-127.sslip.io/health. По проверкам 2026-12-13–14 HTTPS без -k возвращал 200 и healthy/database: ok; HTTP перенаправлялся на HTTPS. В prod /docs, /redoc, /openapi.json возвращают 404; [снимок схемы](docs/openapi.json) доступен в репозитории.

- [ADR 006: принято 2026-12-14](docs/adr/006-production-environment.md), отдельное принятие — [№32](https://github.com/qorvexel/app-conf-project-pcpulse/pull/32).
- [Отчёт VPS и границы измерений](docs/practice-7-vps-verification.md).
- [Внешняя приёмка по URL 8.1–8.2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/29#issuecomment-7683596726); исполнители сетевых и серверных проверок разделены.
- [Сервер практики №7, исходные выводы (issue закрыто)](https://github.com/qorvexel/app-conf-project-pcpulse/issues/33).

Способ A: после успешного publish оператор вручную запускает скрипт с полным опубликованным SHA-тегом. На VPS из отдельного клона /home/pcpulse/pcpulse:

~~~sh
cd /home/pcpulse/pcpulse
sh deploy/deploy.sh sha-<полный-SHA-из-main>
docker compose --env-file deploy/.env -f deploy/compose.yaml ps
curl --fail-with-body --connect-timeout 10 --max-time 20 https://48-102-160-127.sslip.io/health
~~~

Подставьте существующий опубликованный тег; номер документационного коммита сам по себе не доказывает его развёртывание. Последний подтвержденный работающий образ на 2026-12-15: sha-b6eec22720da8a1f1d806ccab9ee00ecff8b1fd0. [Замер доставки PR 35](https://github.com/qorvexel/app-conf-project-pcpulse/pull/35#issuecomment-7744058030): merge -> отдельное подтверждение image/HTTPS 200 за 7 мин 1.92 с, сам скрипт 12.49 с. При пересоздании app наблюдались 502, позднее три отдельных тайм-аута; непрерывная доступность не заявляется. Внешний файл last-successful-tag.txt обновлен вручную после повторной проверки image/health в 17:51:00 UTC. Обновление документации в main не означает обновления VPS. В deploy/.env задаются DOMAIN, APP_IMAGE, APP_TAG и серверные секреты; содержимое файла не публикуется. Команды просмотра логов и безопасной процедуры отката — в п. 5/7 ADR 006.

App/db не публикуют host ports; proxy публикует 80/443, SSH 22 — административный доступ. После deploy ожидаются healthy у app/db и Up у proxy; отдельного healthcheck у proxy нет. Сквозной client IP и остальные незавершённые проверки перечислены в ADR и отчёте, приёмка по URL их не закрывает.

## Структура репозитория

| Путь | Назначение |
|---|---|
| main.py | FastAPI, подключение MVP, health/version |
| mvp.py | ORM-модели, bearer-сессии и CRUD отчетов |
| PCPulse/ | Исходники отдельной Windows-программы и старого сервера |
| scripts/smoke_api.py | Явная приемка API после деплоя |
| settings.py | Проверка настроек приложения при старте |
| app_logging.py, persistent_logging.py | События запросов и постоянный файловый лог |
| migrations/, alembic.ini | Миграции схемы БД |
| tests/ | Автоматические тесты |
| pyproject.toml, uv.lock | Зависимости и зафиксированное разрешение версий |
| Dockerfile, compose.yaml | Образ приложения и локальный стек |
| deploy/ | Стек с Caddy, старт приложения и ручной скрипт обновления |
| .github/ | Workflow CI и шаблоны совместной работы |
| docs/ | ADR, схема API, проверки и подготовка защиты |

## Переменные серверного deploy/.env

Шаблон [deploy/.env.example](deploy/.env.example) предназначен для локального Caddy с временным сертификатом. Его DOMAIN=localhost, исторический APP_TAG, CURL_INSECURE=1 и пароль changeme нельзя переносить на VPS как рабочие значения. Ниже источники production-значений, без публикации секретов.

| Переменная | Кто задает и откуда взять | Правило для VPS |
|---|---|---|
| DOMAIN | qorvexel: выбранное DNS-имя, указывающее на VPS | Обязательна для Compose; текущее 48-102-160-127.sslip.io; вопрос соответствия имени заданию при строгом применении открыт |
| APP_IMAGE | qorvexel: адрес пакета GHCR, публикуемого CI этого репозитория | Обязательна; ghcr.io/qorvexel/app-conf-project-pcpulse |
| APP_TAG | Оператор: полный SHA фактического merge main после успешного publish | Обязательна; sha-<40 символов>; сверять image после deploy, не использовать номер PR или синтетический merge PR |
| POSTGRES_PASSWORD | qorvexel генерирует на сервере, например openssl rand -hex 32 | Обязательна и секретна; хранить только в deploy/.env, не показывать config без --quiet |
| LOG_LEVEL | qorvexel выбирает уровень логирования | INFO; умолчание Compose INFO |
| CURL_INSECURE | Оператор; читает deploy.sh | На VPS не задавать 1: это отключает TLS-проверку скрипта. Временный локальный пример не является production-настройкой |
| COMPOSE_PROJECT_NAME | qorvexel задает стабильное имя проекта для изоляции стеков | Для существующего VPS pcpulse-prod; не менять при обновлении |

APP_ENV=prod и LOG_FILE=/var/log/pcpulse/app.jsonl задает production Compose; DATABASE_URL он собирает для app из POSTGRES_PASSWORD и адреса db:5432. Это не дополнительные секреты, которые нужно вручную выводить в отчет. Инициализация нового сервера, схема, порты и правила отката описаны в [ADR 006](docs/adr/006-production-environment.md); фактически выполненные шаги и ограничения в [отчете VPS](docs/practice-7-vps-verification.md).

## Индекс ADR

Статусы сверены с файлами main после PR 36, 2026-12-15. Статус «Принято» означает принятое решение, а не выполнение всех дополнительных испытаний.

| ADR | Решение | Статус |
|---|---|---|
| [001](docs/adr/001-branching-strategy.md) | Стратегия ветвления: GitHub Flow | Принято |
| [002](docs/adr/002-dependency-manager.md) | Менеджер зависимостей | Принято |
| [003](docs/adr/003-configuration.md) | Конфигурация и секреты | Принято |
| [004](docs/adr/004-ci-pipeline.md) | CI-пайплайн | Принято |
| [005](docs/adr/005-testing-and-build.md) | Тестирование и сборка | Принято |
| [006](docs/adr/006-production-environment.md) | Production: деплой и наблюдаемость | Принято |
| [007](docs/adr/007-authenticated-report-mvp.md) | Учетные записи и отчеты замеров | Предложено |

[Подготовка практики 8](docs/practice-8-preparation.md): сценарий, предварительная карта готовности и открытые пункты. До реальной репетиции время презентации и готовность всех отвечать не подтверждены.
