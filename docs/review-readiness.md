# PCPulse: состояние перед повторным внешним ревью

Сверено 12.12.2026. Команда: Кирилл (n1ftyz) и Арсений (qorvexel).
Внешний проверяющий — Илья (Veissez). Отчёт относится к учебной заготовке
FastAPI PCPulse, а не к реализации BookNest или полной программе мониторинга.

## Версии и границы

| Объект | Проверенный SHA | Состояние |
|---|---|---|
| main | fdef9e47a5fb1bb8e7479aedc8d9b8a466b25dbf | Практики №3–5 ещё не интегрированы; старый /health без БД |
| [PR №9](https://github.com/qorvexel/app-conf-project-pcpulse/pull/9) | 261eb0e37fe75b5270604f3745df5eb9b96f6d0d | Открыт; уточнения ADR 001 одобрены Кириллом, CI отсутствует |
| [PR №12](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12) | c5b2ec2b31e18d7bcc62bbd84b9199e1ef8e55c4 | Открыт; конфигурация, стек, хуки и перенесённый CI; lint/secrets успешны |
| [PR №14](https://github.com/qorvexel/app-conf-project-pcpulse/pull/14) | c338c7252b17c1b37f6950fa050c6c31dc4743c6 | Открыт; workflow и ADR 004; lint/secrets успешны |
| [PR №16](https://github.com/qorvexel/app-conf-project-pcpulse/pull/16) | ccd0b57d55721991f03babcb3e0e75db3cb87d77 | Открыт в feature/ci-pipeline; отдельное принятие ADR 003/004 одобрено Кириллом; CI не запускался из-за фильтра main |

Этот комплект документации подготовлен в docs/review-readiness от c338c72. Код, зависимости, lock-файл,
Dockerfile, Compose и workflow не изменены. Уточнения ADR 001 из уже рассмотренного
PR №9 перенесены с сохранением последующих разделов CI. Статусы ADR не меняются:
001/002 — «Принято», 003/004 — «Предложено» в этой ветке; принятие последних
остаётся отдельным изменением PR №16. Одобрение №16 не означает его слияния в main.

Объём сверки: CONTRIBUTING, README, ADR 001–004, схема, шаблон PR, issue №11/13/15
и исходные комментарии внешнего ревьюера в PR №6/10/12/14. Исходный полный текст
методички в репозитории отсутствует: закрытие всех требований курса этим отчётом
не подтверждается. Реализация test/build/publish относится к следующему этапу №6,
не к исправлению замечаний к включённому CI №5.

## Замечания Ильи и ответы по текущей версии

| Замечание / ограничение | Сверка и ответ | Подтверждение |
|---|---|---|
| ADR 001: область запрета force push | Запрет команды действует для main и рабочих веток; техническая защита — для main. Исправление уже принято, новое изменение защиты не требуется | [Подтверждение в PR №6](https://github.com/qorvexel/app-conf-project-pcpulse/pull/6#pullrequestreview-6269348877) |
| ADR 001: владелец недоступен | В ADR описаны Issues, 24 часа, повторное обращение и преподаватель; защита сохраняется. Исправление уже принято | То же ревью PR №6 |
| ADR 003: устаревшее ожидание ревью Кирилла | Устранено в 603b6be, ссылка на ревью 4f14cc8 есть. Это замечание к документу, не дефект Settings | [Comment Ильи](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6294880646), [повторное ревью](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6299642290) |
| Полный скан актуальной истории и очистка пробы | На c5b2ec2 Кирилл отдельно проверил 38 коммитов, no leaks found, exit 0; проба удалена и HEAD прежний. Это не staged-хук | [Результат Кирилла](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593) |
| Независимый Docker-запуск Ильи отсутствует | Проверка Кирилла на другом компьютере выполнена; это не личное выполнение Ильи. Внешний пункт остаётся открытым, дефект кода из отсутствия Docker не следует | [Блокер Ильи](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7613697113), [границы просмотра материалов](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7633647471) |
| CI: сканируются файлы, не история | В secrets используется gitleaks dir; локальный pre-commit проверяет staged. Ограничение намеренное и записано в ADR 004; история проверяется отдельно | [Внешнее ревью workflow](https://github.com/qorvexel/app-conf-project-pcpulse/pull/14#pullrequestreview-6294859792) |
| CI: build должен зависеть от test | Сейчас test/build/publish закомментированы. При включении №6 build потребует lint, secrets и test; простого снятия комментариев недостаточно. Не включаем будущие стадии ради закрытия текущего ревью | То же ревью; ADR 004, приложения В/Г |
| Исторический блок merge | Илья сверил запись автора и текущие Required; самостоятельное воспроизведение прежнего отказа не заявлено. Повторных опасных push для этого отчёта не делали | То же ревью workflow |

Открытых inline-обсуждений в PR №12/14/16 при сверке нет. Внешние Comment
по ADR и workflow не превращаются в новые Approve. Реализация BookNest,
его тесты, зависимости, конфигурация и замечания к нему сюда не переносятся.
Встречное ревью чужого проекта — отдельное командное требование с отдельным
результатом, а не задача изменения кода PCPulse.

## Фактически выполненная проверка Кирилла на Windows

[Полный журнал команд и результатов](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593).
SHA c5b2ec2; Windows PowerShell, Docker Desktop 4.102.0, Engine 29.10.1,
Compose v5.8.1, Git 2.56.0.windows.1, Python хоста 3.14.8, uv 0.13.14,
pre-commit 4.7.0. В контейнере Python 3.11.

Отдельный клон, Compose-проект pcpulse-kirill-8dc5ac504d56, порт 56530,
новый пароль и новый тестовый том. В командах ниже $p12Project — это имя,
$p12Port — этот порт. Секреты не публикуются.

| Выполненные команды | Фактический результат |
|---|---|
| git rev-parse HEAD; git status --short | До и после c5b2ec2, пустой status |
| docker version; docker compose version; docker compose -p $p12Project config --quiet | Версии выше; config exit 0 |
| docker compose -p $p12Project up --build -d --wait --wait-timeout 180 | Новые сеть/том, сборка успешна, оба healthy |
| curl.exe -i http://localhost:$p12Port/health | 200, status=healthy, database=ok |
| docker compose -p $p12Project stop db; curl /health | 503, status=unhealthy, database=unavailable |
| docker compose -p $p12Project start --wait --wait-timeout 120 db; curl /health | Снова 200/database=ok |
| docker inspect с Id, State.StartedAt, RestartCount до/после; compose ps | Тот же app, StartedAt=2026-12-12T00:42:26.236584808Z, restarts=0; оба healthy |
| curl /docs, /redoc, /openapi.json; APP_ENV=prod и compose up -d --wait --wait-timeout 120; повтор curl | dev: 200/200/200; prod: 404/404/404, /health=200; затем dev восстановлен |
| compose exec -T app whoami; sh-проверка command -v uv и /bin/uv | appuser; uv-absent |
| docker run --rm $p12Image без передачи окружения и .env | database_url / Field required, exit 1 |
| py -m uv tool install pre-commit; pre-commit install и run --all-files через py -m uv tool run | Все шесть хуков Passed, exit 0 |
| git add p12_dummy_key.txt; настоящая попытка git commit с фиктивным ключом | Именно Gitleaks: aws-access-token, одна находка, exit 1; HEAD не изменился |
| git restore --staged -- p12_dummy_key.txt; Remove-Item пробного файла; Test-Path | Проба убрана из индекса и удалена, False, status пуст |
| Gitleaks 8.28.0 git /repo --redact --no-banner --no-color -v с read-only томом и safe.directory=/repo | 38 commits scanned, no leaks found, exit 0; отдельный скан истории |
| docker compose -p $p12Project down -v; compose ps -a; volume/network ls с меткой проекта | Удалены только тестовые ресурсы, списки пусты; образы/клон оставлены |

Настройка Docker/WSL и установка uv были подготовкой среды. TLS, хуки и защита
не отключались. Размеры образов, холодный кеш и визуальная проверка Swagger
Кириллом в этом запуске не измерялись и не заявляются. Замеры 311→248 MB и
78.6→59.5 MB — [результаты Арсения](https://github.com/qorvexel/app-conf-project-pcpulse/issues/11#issuecomment-7605343129),
включающие добавление pydantic-settings, не изолированный эффект multi-stage.

## Дополнительная техническая сверка 12.12.2026

Среда выполнения — отдельный облачный Linux-клон, Python 3.11.18,
uv 0.13.13, HEAD c338c72 до документальных правок. Это не Windows Кирилла
и не независимый запуск внешнего ревьюера.

| Команда | Полученный результат |
|---|---|
| uv sync --locked | Resolved 31 packages; Installed 29 packages; exit 0 |
| uv run ruff check . | All checks passed! |
| uv run ruff format --check . | До правок: 10 files already formatted; после добавления отчёта: 11 files already formatted |
| uv run mypy . | Success: no issues found in 2 source files |
| git diff origin/main...HEAD --check; git diff --check | Без вывода, exit 0 |
| docker --version | docker: command not found; нового контейнерного запуска здесь нет |
| uv tool run pre-commit run --all-files | Пять обычных хуков Passed; Gitleaks не запустился: Executable docker not found, общий exit 3; полный прогон не пройден |
| uv run python с subprocess Uvicorn и urllib.request | Реальные HTTP-проверки ниже; временные процессы остановлены |

После сетевых повторов загрузка зависимостей завершилась успешно; uv перешёл
с hardlink на копирование между файловыми системами. Lock-файл не менялся.
TLS не отключался. Приложение запускалось командой `.venv/bin/python -m uvicorn
main:app --host 127.0.0.1 --port <свободный порт>` в dev и prod с недоступной
тестовой БД `postgresql://postgres@127.0.0.1:1/app`. Каждый запрос выполнялся
через urllib.request; статусы и JSON сверены утверждениями Python.

```text
without DATABASE_URL: exit 1 database_url / Field required
dev / 200 {"message":"Hello World"}
dev /version 200 {"version":"0.2.0","team":"PCPulse"}
dev /health 503 {"status":"unhealthy","database":"unavailable"}
dev /docs 200; /redoc 200; /openapi.json 200
prod / 200 {"message":"Hello World"}
prod /version 200 {"version":"0.2.0","team":"PCPulse"}
prod /health 503 {"status":"unhealthy","database":"unavailable"}
prod /docs 404; /redoc 404; /openapi.json 404
```

Успех SELECT 1 с настоящей БД подтверждён Windows-проверкой выше, а не этой
проверкой с недоступным адресом. Мок БД не использовался.

Повторно прочитаны реальные логи Actions:

- [PR №12, прогон 48857376893](https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/48857376893):
  lint 150238685175 и secrets 150238685649 успешны; Ruff All checks passed,
  9 files already formatted, mypy без ошибок в 2 файлах, no leaks found.
  Checkout проверял синтетическое слияние b0ff9ea, связанное с c5b2ec2.
- [PR №14, прогон 48803490097](https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/48803490097):
  lint 150047469340 и secrets 150047468823 успешны; Ruff All checks passed,
  10 files already formatted, mypy без ошибок в 2 файлах, no leaks found.
  Checkout проверял синтетическое слияние 501f2ef, связанное с c338c72.

Логи Actions не являются доказательством самостоятельного Docker-запуска Ильи.
Отсутствие CI в PR №16 ожидаемо: база feature/ci-pipeline, фильтр workflow — main.
В PR №9 на 261eb0e CI нет: интеграционный порядок должен обеспечить проверки
после появления workflow, обход Required не используется.

## Что осталось PCPulse

| Пункт | Что требуется дальше | Кто / условие |
|---|---|---|
| Повторное внешнее рассмотрение | Прочитать актуальные документы и доказательства, зафиксировать проверенный SHA, замечания или результат | Veissez; срок ещё не согласован |
| Независимый внешний Docker-запуск | Отдельный клон/проект/порт/пароль, реальные команды и очистка; либо явно сохранить блокер | Veissez, компьютер с работающим Docker; запуск Кирилла это не заменяет |
| ADR 003/004 | Отдельный PR №16 имеет согласованное основание, но открыт; после зависимых PR нужны main, финальный diff, CI и ревью | Автор qorvexel; в этом этапе не сливаем и статусы не меняем |
| Зависимые PR №9/12/14 | Автор согласует интеграционный порядок; после изменения base/новых коммитов сверяет diff и получает новое ревью/Required | Без force push, изменения защиты и обхода правил |
| Финальный main | После будущей интеграции зелёный push-прогон, чистый клон и самопроверка обоих участников | До merge фактически невыполнимо; не отмечено завершённым |
| Улучшение процесса №13 | На следующей передаче заранее указать проверяющего, SHA, среду/источник и срок либо блокер; после получить вердикт | Ответственный qorvexel; прошлый вердикт «частично выполнено» не переписываем |
| Встречное ревью | Отдельно завершить подтверждение рассмотрения актуального workflow другой команды | Не переносить задачи и дефекты BookNest в код PCPulse |
| Практика №6 | Реализовать тесты, build/publish и зависимости стадий по заданию следующего этапа | Здесь не включались; это не дефект работающих lint/secrets |

## Передача этого комплекта

Назначенный внешний проверяющий — Veissez. Объём: документы, ссылки и ответы
на прежние замечания; для workflow источник — логи Actions. Docker-пункты
подтверждены отдельным запуском Кирилла, но личный запуск Ильи остаётся его
отдельной проверкой. Блокер срока: дата ответа Ильёй ещё не согласована;
доступность Docker у него для нового запуска не подтверждена.

До фактической передачи этот блок должен находиться в описании PR вместе
с SHA опубликованного коммита. Ожидается результат Ильи со ссылкой; прошлый
вердикт №13 не меняется автоматически из-за заполнения нового шаблона.
