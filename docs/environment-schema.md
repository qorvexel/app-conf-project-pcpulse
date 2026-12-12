# Схема окружения проекта

> Исторические результаты ниже сохранены с исходными SHA. Текущие выводы и различия веток уточнены в заключительном разделе «Актуализация доказательств 12.12.2026 (PR №17)»; прежнее отсутствие независимого Docker больше не является текущим блокером №12.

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
Независимый запуск Docker внешним ревьюером не выполнен; просмотр материалов
его не заменяет. Последующий аудит ADR 003 на 680499c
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

Размер: исходный образ 311 MB DISK USAGE / 78.6 MB CONTENT SIZE, новый — 248 MB / 59.5 MB. Между замерами добавлен pydantic-settings, поэтому сравнение отражает совокупность изменений. Чистый старт нового Dockerfile после удаления тестового тома подтверждён: том пересоздан, оба сервиса healthy, /health = 200. Ревью сокомандника кода и документации на 680499c выполнено; на этом этапе успешное подключение PostgreSQL и Docker Кирилл самостоятельно не проверял. Независимый внешний Docker-запуск остаётся невыполненным.

## 7. Самостоятельная проверка сокомандника на c5b2ec2

12.12.2026 Кирилл выполнил [отдельный запуск на своём Windows](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593), SHA c5b2ec2b31e18d7bcc62bbd84b9199e1ef8e55c4. Docker Desktop 4.102.0, Engine 29.10.1, Compose v5.8.1; проект pcpulse-kirill-8dc5ac504d56, порт 56530, новый пароль и новый том.

Сборка и config --quiet прошли; app/db healthy. /health: 200 → 503 при stop db → 200 при start db. ID и StartedAt приложения не изменились, RestartCount=0. В dev /docs, /redoc, /openapi.json — 200; в prod — 404 при /health=200. Runtime — appuser без uv; отдельный образ без DATABASE_URL завершился Field required, exit 1.

Все шесть pre-commit хуков прошли. Настоящий пробный коммит отклонён Gitleaks (aws-access-token, exit 1), HEAD не изменился. Отдельный скан доступной истории: 38 commits scanned, no leaks found, exit 0. Проба удалена, Git чистый. down -v удалил только тестовые контейнеры, сеть и том; compose ps -a и списки ресурсов по метке проекта пусты.

Это проверка Кирилла на отдельном компьютере, а не самостоятельный запуск Veissez. На момент этого Windows-запуска внешняя Docker-воспроизводимость ещё не была подтверждена; новые результаты приведены ниже. Проверки участников из main после интеграции остаются открытыми. Сводка замечаний, SHA и оставшихся задач — в [отчёте повторного ревью](review-readiness.md).

## Актуализация доказательств 12.12.2026 (PR №17)

Предыдущие записи об отсутствии независимого Docker относятся к прежнему этапу. [Кирилл на Windows c5b2ec2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593) выполнил отдельный запуск, пробный коммит и скан 38 коммитов. [Veissez на runner c5b2ec2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309432093) независимо подтвердил контейнеры и скан 48 коммитов доступных refs; [Арсений](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7639386604) отдельно проверил 38 коммитов указанной ветки. Диапазоны и исполнители не смешиваются.

Дефект DB_CONNECT_TIMEOUT исправлен **в PR №12**, SHA 1da2bd286a65bfb096d1a5c9a0c14a4310b143d2: Field(default=3, ge=1, le=30), диапазон 1–30 включительно. [Повторный Approve Кирилла](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309663803) подтверждает импорт и статические проверки. [Повторный Approve Veissez](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309662240) подтверждает новый независимый контейнерный прогон исправления: default/1/3/30 приняты; 0/-1/31/строка отклонены без входных данных в ошибке; /health 200→503→200, dev/prod и очистка. Это результаты Ильи, не новый запуск Кирилла.

Код этого PR №17 остаётся от feature/ci-pipeline c338c72: ограничение тайм-аута **сюда не перенесено**, текущие параметры выше описывают эту ветку. Статусы ADR не меняются; принятие ADR 003/004 остаётся отдельным PR №16. Проверки обоих участников из будущего main ещё впереди. Подробные команды, источники и границы — в [отчёте](review-readiness.md).
