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

В API можно зарегистрироваться, войти и создать, посмотреть, изменить или удалить свой отчет. Каждый пользователь видит только свои данные. Сервер сам не считывает датчики ПК: данные передаются через API. Исходники отдельного Windows-клиента с мониторингом и оверлеем лежат в [PCPulse/](PCPulse/). Windows-клиент 0.10.49 показывает вход и регистрацию до мониторинга. Подключение к тому же серверу, установка и запуск: [Windows](PCPulse/windows/README.md). Подробные отчеты, профиль и анализ доступны через `/desktop/api/v1/` после обновления API с миграцией `20261216_desktop`.

[Публичный сервер](https://48-102-160-127.sslip.io/) · [Проверка состояния сервера](https://48-102-160-127.sslip.io/health)

## Запуск через Docker Compose

Нужны Git, Docker с Compose или Docker Desktop и свободный порт 8000. Если порт занят, измените `APP_PORT` в `.env`.

1. Клонируйте репозиторий и перейдите в его папку:

   ```bash
   git clone https://github.com/qorvexel/app-conf-project-pcpulse.git
   cd app-conf-project-pcpulse
   ```

2. Скопируйте `.env.example` в `.env`: `Copy-Item .env.example .env` в PowerShell или `cp .env.example .env` в Bash. Укажите свой `POSTGRES_PASSWORD` из латинских букв и цифр. Не добавляйте `.env` в Git.
3. Соберите и запустите приложение:

   ```bash
   docker compose up --build -d
   docker compose ps
   ```

Compose запускает PostgreSQL (`db`) и API (`app`). При старте `app` применяет миграции. Дождитесь статуса `healthy` у обоих сервисов. Откройте [Swagger UI](http://localhost:8000/docs) и проверьте [health](http://localhost:8000/health): ожидаются HTTP 200 и `{"status":"healthy","database":"ok"}`.

Посмотреть логи: `docker compose logs -f app`. Остановить сервисы: `docker compose down`. Данные останутся в томе `pgdata`. Команда `docker compose down -v` удаляет этот том вместе с данными.

### Локальный запуск без Compose

Нужны Python 3.11, uv и отдельная PostgreSQL. Укажите `DATABASE_URL` для своей БД, затем выполните:

```bash
uv sync --locked
uv run alembic upgrade head
uv run uvicorn main:app --reload
```

В режиме `dev` доступен Swagger. В `prod` маршруты `/docs`, `/redoc` и `/openapi.json` отключены. Параметры окружения описаны в [ADR 003](docs/adr/003-configuration.md).

## API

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

Для работы с отчетами передайте токен входа: `Authorization: Bearer <токен>`. В Swagger для этого есть кнопка **Authorize**. Пример отчета:

```json
{"title":"Game session","cpu_percent":40,"gpu_percent":80,"ram_percent":50,"fps":60,"duration_seconds":120}
```

Поля запросов и коды ответов: [схема OpenAPI](docs/openapi.json).

## Тесты и сборка

GitHub Actions проверяет стиль, типы и секреты, запускает тесты на отдельной PostgreSQL 16 с миграциями и собирает образ. Задание `desktop-client` отдельно проверяет настоящее окно Qt регистрации и входа через тестовый API и PostgreSQL. Успешная проверка клиента обязательна для сборки. При обновлении `main` образ публикуется в GHCR. Для тестов локально используйте отдельную БД; порядок запуска описан в [ADR 005](docs/adr/005-testing-and-build.md#6-как-запустить-тесты-локально). Правила работы с PR и проверки перед коммитом: [CONTRIBUTING.md](CONTRIBUTING.md).

## Развертывание на сервере

На сервере Caddy принимает запросы по HTTPS. Приложение и БД работают во внутренней сети Docker. После публикации в GHCR оператор вручную запускает `deploy/deploy.sh` с полным тегом `sha-<SHA>` и сверяет тег контейнера и ответ `/health`. Перед обновлением с миграциями нужна резервная копия БД. Новый образ в GHCR сам по себе не обновляет сервер.

Команды обновления, просмотра логов и отката: [ADR 006](docs/adr/006-production-environment.md). Результаты реальных проверок: [отчет по VPS](docs/practice-7-vps-verification.md).

## Структура репозитория

| Путь | Что здесь |
|---|---|
| `main.py`, `mvp.py`, `settings.py` | Серверный API и настройки |
| `migrations/`, `tests/` | Миграции БД и тесты |
| `deploy/`, `.github/workflows/` | Запуск на сервере и проверки GitHub Actions |
| `docs/` | Архитектурные решения, схема API и результаты проверок |
| `PCPulse/` | Исходники отдельного Windows-клиента |

## Архитектурные решения

| ADR | Решение | Статус |
|---|---|---|
| [001](docs/adr/001-branching-strategy.md) | Работа с ветками по GitHub Flow | Принято |
| [002](docs/adr/002-dependency-manager.md) | Зависимости через uv | Принято |
| [003](docs/adr/003-configuration.md) | Настройки приложения и секреты | Принято |
| [004](docs/adr/004-ci-pipeline.md) | Проверки в GitHub Actions | Принято |
| [005](docs/adr/005-testing-and-build.md) | Тесты, сборка и публикация образа | Принято |
| [006](docs/adr/006-production-environment.md) | Деплой, HTTPS и логи | Принято |

