# PCPulse

PCPulse собирает показатели компьютера, анализирует замеры и сохраняет историю отчётов. Программа предназначена для пользователей, которые оценивают производительность ПК и игр.

## Команда

- Судец-Ребров Арсений (@qorvexel) — тимлид, Tech Lead.
- Чувильчиков Кирилл (@n1ftyz) — разработчик.

## Стек технологий

- Python 3.11
- FastAPI
- PostgreSQL
- Docker
- GitHub Actions

## Статус

Проект в разработке.

## Установка и запуск

### Запуск через Docker Compose

Нужно: Docker Engine с Docker Compose или Docker Desktop; свободный порт 8000. В образе используется Python 3.11, устанавливать Python на хосте для этого запуска не требуется.

Клонируйте репозиторий и перейдите в его папку. Для проверки открытого PR переключитесь на его ветку `feature/containerize`.

1. Скопируйте `.env.example` в `.env`: `cp .env.example .env` (PowerShell: `Copy-Item .env.example .env`). Задайте свой `POSTGRES_PASSWORD` из латинских букв и цифр. Если 8000 занят, измените `APP_PORT` в `.env`, например на 8001.
2. Проверьте конфигурацию: `docker compose config --quiet`. Успешная проверка не выводит текст.
3. Запустите стек: `docker compose up --build`. Дождитесь `Application startup complete.`; первая инициализация БД может занять до двух минут. Для запуска в фоне добавьте `-d`.
4. Во втором терминале проверьте `docker compose ps`: сервис `db` должен быть `healthy`, `app` — запущен.
5. Выполните `curl -i http://localhost:8000/health` (PowerShell: `curl.exe -i http://localhost:8000/health`). Ожидается HTTP 200 и `{"status":"healthy","database":"ok"}`. При другом `APP_PORT` замените порт в адресе.

Swagger UI: http://localhost:8000/docs. База доступна приложению по адресу `db:5432`, порт БД на хост не публикуется.

Остановка: `docker compose down` сохраняет данные в томе `pgdata`. Команда `docker compose down -v` удаляет том вместе с данными; используйте её для чистого тестового старта, затем выполните `docker compose up --build`.

Проверка отказа БД: `docker compose stop db`, затем запрос `/health` — HTTP 503 и `{"status":"unhealthy","database":"unavailable"}`. После `docker compose start db` и ожидания готовности БД `/health` снова отвечает 200 без перезапуска приложения.

### Локальная разработка

Нужны Python 3.11, установленный uv и доступная PostgreSQL. Выполните `uv sync --locked`, задайте `DATABASE_URL` для своей БД и запустите `uv run uvicorn main:app --reload`. Без доступной БД `/health` возвращает 503. Локальный `.env` автоматически читает Compose, для запуска через uv переменную окружения задайте отдельно.

Зависимости описаны в `pyproject.toml` и зафиксированы в `uv.lock`. После их изменения обновляйте и коммитьте оба файла.

## API

| Метод и путь | Ответ | Назначение |
|---|---|---|
| `GET /` | `{"message": "Hello World"}` | Проверка, что приложение отвечает |
| `GET /health` | `{"status":"healthy","database":"ok"}` (200); `{"status":"unhealthy","database":"unavailable"}` (503) | Проверка подключения к БД; без DATABASE_URL — 503 и `database: "DATABASE_URL is not set"` |
| `GET /version` | `{"version":"0.2.0","team":"PCPulse"}` | Версия приложения и команда |
| `GET /docs` | Страница Swagger UI | Документация API, FastAPI генерирует её автоматически |

## Предметная область

- **Основная сущность:** отчёт замера производительности ПК с показателями CPU, RAM, GPU и FPS.
- **Пользователи:** владельцы компьютеров и игроки, которые анализируют производительность и просматривают историю замеров.
- **Планируемые эндпоинты:**
  - создание отчёта — `POST /api/v1/reports`
  - список отчётов — `GET /api/v1/reports`
  - один отчёт — `GET /api/v1/reports/{id}`
  - изменение отчёта — `PUT /api/v1/reports/{id}`
  - удаление отчёта — `DELETE /api/v1/reports/{id}`
