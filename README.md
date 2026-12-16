# PCPulse

PCPulse помогает отслеживать производительность компьютера и сохранять результаты замеров. В отчете можно указать нагрузку на CPU, GPU и RAM, частоту кадров и длительность сеанса.

## Команда и контакты

- Арсений Судец-Ребров ([qorvexel](https://github.com/qorvexel)): тимлид, Tech Lead.
- Кирилл Чувильчиков ([n1ftyz](https://github.com/n1ftyz)): разработчик.

## Стек

- Python 3.11, FastAPI, PostgreSQL 16.
- SQLAlchemy для работы с БД, Alembic для миграций, uv для зависимостей.
- Docker Compose для запуска, GitHub Actions для проверок, Caddy для HTTPS на сервере.

## Что уже работает

В API можно зарегистрироваться, войти и создать, посмотреть, изменить или удалить свой отчет. Каждый пользователь видит только свои данные. Сервер сам не считывает датчики ПК: данные передаются через API. Исходники отдельного Windows-клиента с мониторингом и оверлеем лежат в [PCPulse/](PCPulse/). Клиент пока не подключен к серверной авторизации.

[Публичный сервер](https://48-102-160-127.sslip.io/) · [Проверка состояния сервера](https://48-102-160-127.sslip.io/health)

## Запуск через Docker Compose

Нужны Git, Docker с Compose v2 (`docker compose version`) и свободный порт 8000. Если он занят, задайте другой `APP_PORT` в `.env` и подставьте его в адреса ниже.

1. Склонируйте репозиторий:

   ```bash
   git clone https://github.com/qorvexel/app-conf-project-pcpulse.git
   cd app-conf-project-pcpulse
   git ls-files .env.example compose.yaml
   ```

   Последняя команда должна показать `.env.example` и `compose.yaml`.
2. Создайте `.env`: `cp .env.example .env` в Bash или `Copy-Item .env.example .env` в PowerShell. Замените `changeme` на свой пароль из латинских букв и цифр. Не добавляйте `.env` в Git. Проверка не выводит пароль:

   ```bash
   grep -c '^POSTGRES_PASSWORD=changeme$' .env
   ```

   В PowerShell: `(Select-String -Path .env -Pattern '^POSTGRES_PASSWORD=changeme$').Count`. Ожидается `0`.
3. Соберите и запустите стек:

   ```bash
   docker compose config --quiet
   docker compose up --build -d --wait --wait-timeout 180
   docker compose ps
   ```

   Конфигурация проверяется без вывода секретов. Сервисы `app` и `db` должны стать `healthy`. При старте приложение применяет миграции.
4. Проверьте запуск: `curl -i http://localhost:8000/health`, в PowerShell используйте `curl.exe`. Ожидаются HTTP `200` и `{"status":"healthy","database":"ok"}`. В режиме `dev` откройте [Swagger UI](http://localhost:8000/docs).

Логи: `docker compose logs -f app`. Остановка: `docker compose down`. Данные останутся в томе `pgdata`. Команда `docker compose down -v` удаляет том вместе с данными.

### Локальный запуск без Compose

Нужны Python 3.11, uv и отдельная PostgreSQL. Укажите `DATABASE_URL` для своей БД, затем выполните:

```bash
uv sync --locked
uv run alembic upgrade head
uv run uvicorn main:app --reload
```

В режиме `dev` доступен Swagger. В `prod` маршруты `/docs`, `/redoc` и `/openapi.json` отключены. Параметры окружения описаны в [ADR 003](docs/adr/003-configuration.md).

## API

Серверный API в этой ветке: версия `0.3.0`. Например, `curl http://localhost:8000/version` (PowerShell: `curl.exe`) возвращает `{"version":"0.3.0","team":"PCPulse"}`. Публичный сервер может быть на другом теге. В dev доступны [Swagger UI](http://localhost:8000/docs) и [живая схема](http://localhost:8000/openapi.json). В prod `/docs`, `/redoc` и `/openapi.json` возвращают `404`; используйте [сохраненную OpenAPI-схему](docs/openapi.json).

| Метод и путь | Что делает |
|---|---|
| `GET /`, `GET /version` | Проверяют, что API отвечает, и показывают его версию |
| `GET /health` | Проверяет БД: 200, если она доступна, и 503 при отказе |
| `POST /auth/register`, `POST /auth/login` | Создают учетную запись и выдают токен для входа |
| `GET /auth/me`, `POST /auth/logout` | Показывают текущего пользователя и завершают его сессию |
| `GET /api/v1/reports?limit=20&offset=0` | Показывает свои отчеты постранично |
| `POST /api/v1/reports` | Сохраняет новый отчет |
| `GET /api/v1/reports/{id}` | Открывает один свой отчет |
| `PUT /api/v1/reports/{id}` | Заменяет данные своего отчета |
| `DELETE /api/v1/reports/{id}` | Удаляет свой отчет |

Сначала зарегистрируйтесь и войдите через Swagger, затем скопируйте поле `access_token`. Создание отчета с токеном (Bash, `TOKEN` укажите в локальном окружении):

```bash
curl --fail-with-body -i http://localhost:8000/api/v1/reports \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  --data '{"title":"Game session","cpu_percent":40,"gpu_percent":80,"ram_percent":50,"fps":60,"duration_seconds":120}'
```

В PowerShell, где токен записан в `$env:TOKEN`:

```powershell
$report = @{title='Game session'; cpu_percent=40; gpu_percent=80; ram_percent=50; fps=60; duration_seconds=120}
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/reports -Headers @{Authorization="Bearer $env:TOKEN"} -ContentType 'application/json' -Body ($report | ConvertTo-Json)
```

Ожидается `201 Created` с ID отчета. Примеры остальных запросов, ответов и ошибок есть в [OpenAPI](docs/openapi.json). После правок API обновите схему из корня репозитория:

```bash
uv run python scripts/export_openapi.py
git diff --exit-code -- docs/openapi.json
```

Если отличий нет, схема совпадает с кодом. Если есть изменения, проверьте и добавьте обновленный файл в коммит. Доступ к БД для выгрузки не нужен.

## Тесты и сборка

GitHub Actions проверяет стиль, типы и секреты, запускает тесты на отдельной PostgreSQL 16 с миграциями и собирает образ. При обновлении `main` образ публикуется в GHCR. Для тестов локально используйте отдельную БД; порядок запуска описан в [ADR 005](docs/adr/005-testing-and-build.md#6-как-запустить-тесты-локально). Правила работы с PR и проверки перед коммитом: [CONTRIBUTING.md](CONTRIBUTING.md).

## Развертывание на сервере

Нужен подготовленный VPS: Ubuntu, Docker с Compose v2, SSH-ключ, публичное имя и открытые 22, 80 и 443. На сервере Caddy принимает HTTPS, приложение и БД доступны только внутри Docker-сети. Файлы запуска лежат в [deploy/](deploy/), причины выбора и порядок отката в [ADR 006](docs/adr/006-production-environment.md).

1. Подключитесь по SSH под учетной записью, которую выдал администратор. На новом VPS клонируйте репозиторий:

   ```bash
   ssh pcpulse@48-102-160-127.sslip.io
   git clone https://github.com/qorvexel/app-conf-project-pcpulse.git
   cd app-conf-project-pcpulse
   ls deploy
   ```

   Последняя команда должна показать `compose.yaml`, `Caddyfile` и `deploy.sh`. На уже настроенном сервере перейдите в существующий клон и выполните `git pull --ff-only origin main` вместо клонирования.
2. При первом запуске создайте файл `deploy/.env` по [примеру](deploy/.env.example), только на сервере. Например, `install -m 600 deploy/.env.example deploy/.env` при первом запуске. При обновлении существующий файл не заменяйте.

   | Переменная | Что указать |
   |---|---|
   | `DOMAIN` | Публичное имя, например `48-102-160-127.sslip.io` |
   | `APP_IMAGE` | `ghcr.io/qorvexel/app-conf-project-pcpulse` |
   | `APP_TAG` | Опубликованный тег `sha-<полный SHA>` из [Packages](https://github.com/qorvexel/app-conf-project-pcpulse/pkgs/container/app-conf-project-pcpulse) |
   | `POSTGRES_PASSWORD` | Пароль БД, заданный администратором на сервере. Замените `changeme`, используйте латинские буквы и цифры |
   | `LOG_LEVEL` | Необязательно, по умолчанию `INFO` |
   | `CURL_INSECURE` | Для публичного HTTPS оставьте `0`; проверку сертификата не отключаем |

   Проверьте конфигурацию: `docker compose --env-file deploy/.env -f deploy/compose.yaml config --quiet`. При успехе команда завершится без вывода.
3. Дождитесь публикации образа в GHCR и запустите `sh deploy/deploy.sh sha-<полный SHA>` из корня репозитория, подставив реальные 40 символов. Перед обновлением с миграциями сделайте резервную копию БД. Ожидаются код выхода `0` и `health through proxy: 200`. Новый образ в GHCR сам по себе сервер не обновляет.
4. Сверьте образ и ответ снаружи:

   ```bash
   APP_ID=$(docker compose --env-file deploy/.env -f deploy/compose.yaml ps -q app)
   docker inspect "$APP_ID" --format 'image={{.Config.Image}} health={{.State.Health.Status}}'
   curl --fail --max-time 15 -i https://48-102-160-127.sslip.io/health
   ```

   Образ должен иметь переданный тег, состояние `healthy`, а HTTPS-запрос без `-k` должен вернуть `200`. Подтвержденный рабочий тег сохраняется вручную. Как посмотреть логи или откатить образ: [ADR 006, пункты 5 и 7](docs/adr/006-production-environment.md#5-версия-запуск-и-откат). Что было реально проверено: [отчет по VPS](docs/practice-7-vps-verification.md).

## Структура репозитория

| Путь | Что здесь |
|---|---|
| `main.py`, `mvp.py`, `settings.py` | Серверный API и настройки |
| `migrations/`, `tests/` | Миграции БД и тесты |
| `deploy/`, `.github/workflows/` | Запуск на сервере и проверки GitHub Actions |
| `docs/` | Архитектурные решения, схема API и результаты проверок |
| `PCPulse/` | Исходники отдельного Windows-клиента |

## Архитектурные решения (ADR)

| № | Решение | Статус | Файл |
|---|---|---|---|
| 001 | Работа с ветками по GitHub Flow | Принято | [001-branching-strategy.md](docs/adr/001-branching-strategy.md) |
| 002 | Зависимости через uv | Принято | [002-dependency-manager.md](docs/adr/002-dependency-manager.md) |
| 003 | Настройки приложения и секреты | Принято | [003-configuration.md](docs/adr/003-configuration.md) |
| 004 | Проверки в GitHub Actions | Принято | [004-ci-pipeline.md](docs/adr/004-ci-pipeline.md) |
| 005 | Тесты, сборка и публикация образа | Принято | [005-testing-and-build.md](docs/adr/005-testing-and-build.md) |
| 006 | Деплой, HTTPS и логи | Принято | [006-production-environment.md](docs/adr/006-production-environment.md) |
