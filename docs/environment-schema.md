# Схема окружения проекта

**Команда:** PCPulse
**Проект:** мониторинг показателей компьютера, анализ замеров и история отчётов.
**Дата актуализации:** 2026-12-12

## 0. Кто что делал

| Участник | Роль | Что конкретно сделал |
|---|---|---|
| Судец-Ребров Арсений, qorvexel | Автор схемы и ADR 002 | Предложил uv, подготовил Dockerfile, Compose и описание окружения |
| Чувильчиков Кирилл, n1ftyz | Разработчик | Перенёс зависимости на uv, добавил проверку БД в /health |

## 1. Схема

```mermaid
flowchart LR
    client["Браузер или curl"] -->|"APP_PORT:8000"| app["app: FastAPI"]
    app -->|"db:5432"| db[("db: PostgreSQL 16")]
    db --- volume[("pgdata")]
```

## 2. Таблица сервисов

| Сервис | Образ или сборка | Порты хост:контейнер | Переменные окружения (имена) | Тома | Зависит от (условие) | Healthcheck |
|---|---|---|---|---|---|---|
| app | build: .; Python 3.11-slim; builder: uv 0.13.14; runtime: appuser без uv | ${APP_PORT:-8000}:8000 — браузер и curl с хоста | DATABASE_URL, APP_ENV | Нет | db: service_healthy | Python urlopen /health; interval 10s, timeout 5s, start_period 10s, retries 3 |
| db | postgres:16 | Не опубликованы; 5432 доступен app в сети Compose | POSTGRES_PASSWORD, POSTGRES_DB | pgdata:/var/lib/postgresql/data | Нет | pg_isready -h localhost -U postgres -d app; interval 5s, timeout 3s, retries 10, start_period 30s |

Compose читает POSTGRES_PASSWORD, APP_PORT и APP_ENV из локального .env. В Git хранится только .env.example. Имя базы — app, пользователь — postgres. Дополнительных сервисов нет.

## 3. Ответы на контрольные вопросы

1. **Адрес базы.** Шаблон без пароля: postgresql://postgres@db:5432/app. Приложение получает полную строку в DATABASE_URL. Хост db — имя сервиса, localhost внутри app указывал бы на само приложение. Пароль подставляет Compose из POSTGRES_PASSWORD.
2. **Судьба данных.** docker compose down сохраняет именованный том pgdata. docker compose down -v удаляет том и данные.
3. **Образ и запуск.** При сборке копируются pyproject.toml и uv.lock, устанавливаются зависимости, затем копируется код. Локальные .venv/, venv/, .git и .env исключены через .dockerignore. Созданная при сборке .venv внутри образа остаётся. DATABASE_URL с паролем передаётся при запуске.
4. **Миграции.** Образ postgres создаёт пустую базу app при инициализации нового тома. /health выполняет SELECT 1 без прикладных таблиц. Таблицы отчётов и миграции пока не реализованы; гипотеза для следующего этапа — отдельные миграции вместе с CRUD.
5. **Запуск и проверка.** После копирования .env.example в .env и задания своего пароля: docker compose up --build. Проверка: docker compose ps показывает db healthy; GET http://localhost:8000/health возвращает 200 и {"status":"healthy","database":"ok"}. Если APP_PORT изменён, используйте его значение. Результат подтверждён на Windows Арсения: Docker 29.10.1, Compose v5.8.1, порт 8001.

## 4. Проверка схемы внешним ревьюером

Veissez проверил документы и diff, выполнил uv sync --locked и локальные HTTP-проверки.
[Approve PR №10](https://github.com/qorvexel/app-conf-project-pcpulse/pull/10#pullrequestreview-6288699735)
относится к материалам практики №3. Docker-команды выполнял Арсений; результаты
рассмотрены по материалам автора.

В практике №4 Veissez [одобрил реализацию af1d047 по коду и материалам автора](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6291078240):
подтверждены очистка пробного файла и отдельный скан 31 коммита без находок.
На этапе af1d047 независимый запуск Docker внешним ревьюером ещё не был выполнен; просмотр материалов его не заменял. Новый независимый результат на c5b2ec2 приведён ниже. Последующий аудит ADR 003 на 680499c
[проверил Кирилл](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6291511513).

## 5. Что изменено по замечаниям

В ревью PR №10 дефектов не обнаружено. Кирилл одобрил код и документацию PR №12
на 680499c, оставив [неблокирующее замечание](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#discussion_r4881967785)
об устаревшем статусе приёмки. В этой правке статус уточнён: принятие реализации
по материалам автора отделено от невыполненного независимого Docker-запуска.
[Повторная проверка 4f14cc8 Кириллом выполнена](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6291986161), обсуждение закрыто.

## 6. Проверки перед приёмкой

Проверено 2026-12-10 на Windows Арсения:

- docker compose up --build -d: образ собран за 18,2 с по выводу BuildKit, PostgreSQL healthy, приложение запущено на порту 8001.
- / и /version вернули HTTP 200 и прежние ответы; Swagger UI визуально отображает три эндпоинта.
- /health с работающей БД — 200 и {"status":"healthy","database":"ok"}; после docker compose stop db — 503 и {"status":"unhealthy","database":"unavailable"}; после start db — снова 200 без перезапуска app. Обработчик открывает новое соединение при каждом запросе.
- После добавления комментария в main.py шаг RUN uv sync --locked --no-dev --no-install-project получил CACHED, COPY . . выполнен заново. Временная правка отменена через git restore main.py.
- Кирилл проверил uv sync --locked, запуск и ответы без доступной БД на Linux/Python 3.11.18.

Дополнительно на компьютере Арсения подтверждены: config --quiet, отсутствие .env в /app отдельного контейнера, / = 200 без БД, удаление и пересоздание тестового тома, чистый старт практики №3 на порту 8002.

Практика №4: обязательный DATABASE_URL проверяется при старте; dev /docs = 200, prod /docs, /redoc и /openapi.json = 404 при /health = 200. Новый образ собран: whoami = appuser, /bin/uv отсутствует; без DATABASE_URL контейнер завершается. HEALTHCHECK: healthy → unhealthy после stop db → healthy после start db. При правке кода установка зависимостей CACHED.

Размер: исходный образ 311 MB DISK USAGE / 78.6 MB CONTENT SIZE, новый — 248 MB / 59.5 MB. Между замерами добавлен pydantic-settings, поэтому сравнение отражает совокупность изменений. Чистый старт нового Dockerfile после удаления тестового тома подтверждён: том пересоздан, оба сервиса healthy, /health = 200. Ревью сокомандника кода и документации на 680499c выполнено; успешное подключение PostgreSQL и Docker Кирилл самостоятельно не проверял. Это историческое состояние до повторного внешнего запуска, приведённого ниже.

## 7. Независимые проверки и исправление тайм-аута

[Кирилл самостоятельно проверил c5b2ec2 на Windows](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593): отдельный проект, новый том, /health 200→503→200 без перезапуска app, dev/prod, appuser без uv, fail-fast, хуки, отклонение пробного коммита и очистка.

[Veissez независимо проверил тот же c5b2ec2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309432093) на GitHub-hosted Ubuntu runner, Docker 29.4.2 / Compose v5.1.3: [лог](https://github.com/Veissez/booknest-api/actions/runs/48913870788/job/150435820671). Новый том после down -v, сборка без кэша, здоровье БД, dev/prod, состав runtime и очистка подтверждены. Штатный /app/.venv из builder допустим; локальный venv, .git и .env исключены. Это не просмотр снимков Арсения и не запуск на его компьютере.

Результаты истории разделены: [38 коммитов ветки у Арсения](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7639386604); 38 у Кирилла; 48 доступных refs в полном клоне runner Veissez. Все указанные сканы без находок; они не равны по диапазону.

Внешний проверяющий обнаружил принятие DB_CONNECT_TIMEOUT=0. В [afe9bd4](https://github.com/qorvexel/app-conf-project-pcpulse/commit/afe9bd48adc7c30a663f0debc03de9dfff84c0b3) параметр ограничен целыми 1–30 секундами, умолчание 3; Compose по-прежнему не передаёт его явно. Ошибочные значения отклоняются при старте. Первоначальная валидация проверена отдельно от Docker-прогона c5b2ec2. Последующее повторное ревью 1da2bd2 приведено ниже. Проверки основной ветки после интеграции ещё не выполнялись.


## Актуализация доказательств 12.12.2026 (PR №17)


Предыдущие записи об отсутствии независимого Docker относятся к прежнему этапу. [Кирилл на Windows c5b2ec2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593) выполнил отдельный запуск, пробный коммит и скан 38 коммитов. [Veissez на runner c5b2ec2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309432093) независимо подтвердил контейнеры и скан 48 коммитов доступных refs; [Арсений](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7639386604) отдельно проверил 38 коммитов указанной ветки. Диапазоны и исполнители не смешиваются.

Дефект DB_CONNECT_TIMEOUT исправлен **в PR №12**, SHA 1da2bd286a65bfb096d1a5c9a0c14a4310b143d2: Field(default=3, ge=1, le=30), диапазон 1–30 включительно. [Повторный Approve Кирилла](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309663803) подтверждает импорт и статические проверки. [Повторный Approve Veissez](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309662240) подтверждает новый независимый контейнерный прогон исправления: default/1/3/30 приняты; 0/-1/31/строка отклонены без входных данных в ошибке; /health 200→503→200, dev/prod и очистка. Это результаты Ильи, не новый запуск Кирилла.

После слияния №12, №9 и №14 исправление тайм-аута получено через main 2ec4acafb0b428f202e2deff28e9ce5317d9c389. Ветка №17 синхронизирована с этой базой; код, зависимости, lock, Docker/Compose, pre-commit и workflow сохранены из main. ADR 003/004 остаются «Предложено»; принятие — отдельный №16. Проверки каждого участника из итогового main ещё предстоят.
