# PCPulse: состояние проверок

Дата сверки: 16.12.2026.

- Регистрация, сессии и CRUD отчетов интегрированы в PR №40, main c2fc838dcc4ec16e5b8d06bd812a294fdd216e58.
- [Main CI](https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/49752317376): lint/secrets/test/build/publish успешны; 36 passed, покрытие 96.97%.
- [Независимый Windows-запуск n1ftyz](https://github.com/qorvexel/app-conf-project-pcpulse/pull/40#issuecomment-7756460885): 24.3102044 с, app/db healthy, health 200, smoke 0 и очистка тестовых ресурсов.
- Исправления документации, HTTP 400, OpenAPI и контекста пользователя находятся в PR №43. Перед интеграцией нужны CI и независимое review итогового SHA.
- Последний подтвержденный VPS-образ: b6eec22720da8a1f1d806ccab9ee00ecff8b1fd0. Обновление API и применение новой миграции требуют отдельной серверной приемки.
- Текущий план защиты и таблица готовности: [подготовка практики 8](practice-8-preparation.md).

## История проверок практик 3–4

Ниже сохранены исходные записи с датами и SHA. Их статусы и ожидавшиеся действия относятся к соответствующим этапам. Актуальное состояние приведено выше.


## Актуальная сводка — 2026-12-14

Документальная база сверки: main aabec64bacf813749e6b1f64d596e5c881a1afbc после слияния №29/32. Это не SHA подтверждённого серверного образа. Записи ниже раздела «Исторический отчёт» описывают прежние этапы и не являются текущим списком блокеров. Новых Docker/VPS-прогонов при этой сверке нет.

| Пункт практики №7 | Состояние / доказательство |
|---|---|
| Реализация deploy, прокси и логов | №26–28/30–31 интегрированы; [ADR 006](adr/006-production-environment.md) описывает способ A, Caddy, SHA-образы и постоянные JSON-логи |
| Авторский серверный прогон | [Отчёт VPS](practice-7-vps-verification.md): образ 3949230984f4203dc6c6efd7b0edad4d74a50154; pull 20.36 с, первый up 17.67 с, health 200; restart, короткий отказ БД, сохранность после recreate, rollback и возврат — qorvexel |
| Внешняя приёмка по URL | [Заключение Veissez, 8.1–8.2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/29#issuecomment-7683596726) завершено; прямой TLS/домашние TCP-пробы — n1ftyz, мобильная проба без VPN/серверные строки — qorvexel |
| Документальное ревью и принятие | [№29](https://github.com/qorvexel/app-conf-project-pcpulse/pull/29) и [№32](https://github.com/qorvexel/app-conf-project-pcpulse/pull/32) слиты после Approve n1ftyz; ADR 006 принят 2026-12-14 |
| CI принятия | [49342331993](https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/49342331993), HEAD 240609bd06356cac8412041055ebd6d9d5757abb: lint/secrets/test/build success, publish skipped, 23 passed, TOTAL 94%. Новый HEAD требует собственного CI |
| README и prod-настройки | Публичный URL/порядок deploy в README; датированная запись ADR 003 с правами .env и выключенными prod docs; секреты не публикуются |
| Ситуация I: подготовка VPS | [Issue №33](https://github.com/qorvexel/app-conf-project-pcpulse/issues/33) создано позднее подготовки; свежие исходные выводы чек-листа ещё нужны |
| Ретроспектива модуля 3, этап 9 | [Вердикт n1ftyz «выполнено на этом примере»](https://github.com/qorvexel/app-conf-project-pcpulse/issues/24#issuecomment-7663657181), №24 закрыто; прежний вердикт №13 не меняется |

### Открытые пункты и границы

- Приложить к №33 выводы подготовки VPS, включая отказ SSH без ключа; сводка не заменяет исходный stdout. Ответственный — qorvexel.
- Итог по шаблону шага 7.4 должен содержать publish, фактически развёрнутый тег и наблюдения обновления. Время merge → версия для серверного прогона не измерено; 1.92 с — повторный deploy того же образа. Новые документационные SHA не объявляются развёрнутыми.
- ДЗ 3: репетиция rollback/возврата выполнена qorvexel: 12.99/12.94 с; окна успешных наблюдений 7.6343324/8.3729168 с не выдаются за точный непрерывный простой. Исходный журнал остаётся у автора; вывод цикла/deploy следует приложить к PR практики для полного комплекта доказательств.
- ДЗ 4: у строк карты DoD есть команда и результат либо ограничение. Отдельно не подтверждены полный двухминутный отказ БД, реальное совпадение в ротированном файле, все ветви неудачного deploy/ведения рабочего тега и продление сертификата. Это не закрывается приёмкой URL.
- Сквозной client IP — бонус шага 8, остаётся непроверенным end-to-end, хотя выбранное доверие прокси описано и тестируется отдельно.
- Встречная приёмка сервиса другой команды по шагу 8.1: ссылку на результат PCPulse нужно отдельно сверить/приложить. Старые ревью BookNest и проверка диагнозов практики №6 её не заменяют.
- Имя sslip.io отличается от примера собственного домена/DuckDNS; согласование преподавателя не заявляется.

Сверка не является формальным зачётом и не даёт точного процента завершения. Принятое архитектурное решение, покрытие тестами и выполнение всех обязательных артефактов — разные показатели.

## Исторический отчёт перед повторным ревью — 2026-12-12

Сверено 12.12.2026. Команда: n1ftyz и qorvexel.
Внешний проверяющий — Veissez. Отчёт относится к учебной заготовке
FastAPI PCPulse, а не к реализации BookNest или полной программе мониторинга.

## Версии и границы

| Объект | Проверенный SHA | Состояние |
|---|---|---|
| main | 2ec4acafb0b428f202e2deff28e9ce5317d9c389 | №12, №9 и №14 слиты; push-CI 48979289518 успешен |
| PR №12 | 1da2bd286a65bfb096d1a5c9a0c14a4310b143d2 | Слит merge-коммитом ef4262e0006df756ea0e5da45daddac12b765e2d после повторных Approve |
| PR №9 | 4f051e2351b2025d9d1c2160d849421f8d42d664 | Слит merge-коммитом 5de16de3c24a93bf5c9fc9cf4677226781d72b6f; четыре формулировки ADR 001 сохранены |
| PR №14 | cf54e6d097da11c79a98dc0a69b230f7fe8739fe | Слит после повторных Approve n1ftyz/Veissez; только три документа отличались от main |
| PR №16 | ccd0b57d55721991f03babcb3e0e75db3cb87d77 | Прежний HEAD; принятие ADR требует синхронизации, новых CI и ревью |

PR №17 синхронизируется с main 2ec4acaf обычным merge без переписывания истории.
Исходный комплект 5b91d76 и рассмотренный 36f987b остаются историческими версиями.
Код с Field(default=3, ge=1, le=30), README и документы исправления получены из main;
прежнее утверждение «исправление сюда не перенесено» больше не действует.
Runtime, зависимости, lock, Docker/Compose, pre-commit и workflow не меняются.
Статусы ADR: 001/002 — «Принято», 003/004 — «Предложено»; их принятие остаётся №16.
Текущий SHA синхронизации и результаты CI/ревью фиксируются в описании PR.

Объём сверки: CONTRIBUTING, README, ADR 001–004, схема, шаблон PR, issue №11/13/15
и исходные комментарии внешнего ревьюера в PR №6/10/12/14. Исходный полный текст
методички в репозитории отсутствует: закрытие всех требований курса этим отчётом
не подтверждается. Реализация test/build/publish относится к следующему этапу №6,
не к исправлению замечаний к включённому CI №5.

## Замечания Veissez и ответы по текущей версии

| Замечание / ограничение | Сверка и ответ | Подтверждение |
|---|---|---|
| ADR 001: область запрета force push | Запрет команды действует для main и рабочих веток; техническая защита — для main. Исправление уже принято, новое изменение защиты не требуется | [Подтверждение в PR №6](https://github.com/qorvexel/app-conf-project-pcpulse/pull/6#pullrequestreview-6269348877) |
| ADR 001: владелец недоступен | В ADR описаны Issues, 24 часа, повторное обращение и преподаватель; защита сохраняется. Исправление уже принято | То же ревью PR №6 |
| ADR 003: устаревшее ожидание ревью n1ftyz | Устранено в 603b6be, ссылка на ревью 4f14cc8 есть. Это замечание к документу, не дефект Settings | [Comment Veissez](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6294880646), [повторное ревью](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6299642290) |
| Полный скан актуальной истории и очистка пробы | На c5b2ec2 n1ftyz отдельно проверил 38 коммитов, no leaks found, exit 0; проба удалена и HEAD прежний. Это не staged-хук | [Результат n1ftyz](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7640984593) |
| Первоначально Docker у Veissez отсутствовал | Это историческое ограничение прежней среды. Позднее Veissez самостоятельно запустил c5b2ec2 и исправленный 1da2bd2 на GitHub-hosted runner; см. новые результаты ниже | [Блокер Veissez](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7613697113), [границы просмотра материалов](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7633647471) |
| CI: сканируются файлы, не история | В secrets используется gitleaks dir; локальный pre-commit проверяет staged. Ограничение намеренное и записано в ADR 004; история проверяется отдельно | [Внешнее ревью workflow](https://github.com/qorvexel/app-conf-project-pcpulse/pull/14#pullrequestreview-6294859792) |
| CI: build должен зависеть от test | Сейчас test/build/publish закомментированы. При включении №6 build потребует lint, secrets и test; простого снятия комментариев недостаточно. Не включаем будущие стадии ради закрытия текущего ревью | То же ревью; ADR 004, приложения В/Г |
| Исторический блок merge | Veissez сверил запись автора и текущие Required; самостоятельное воспроизведение прежнего отказа не заявлено. Повторных опасных push для этого отчёта не делали | То же ревью workflow |

В повторном ревью №12 Veissez сообщил об отсутствии собственных открытых inline-threads; чужие обсуждения в этом задании не менялись. Внешние Comment
по ADR и workflow не превращаются в новые Approve. Реализация BookNest,
его тесты, зависимости, конфигурация и замечания к нему сюда не переносятся.
Встречное ревью чужого проекта — отдельное командное требование с отдельным
результатом, а не задача изменения кода PCPulse.

## Фактически выполненная проверка n1ftyz на Windows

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
n1ftyz в этом запуске не измерялись и не заявляются. Замеры 311→248 MB и
78.6→59.5 MB — [результаты qorvexel](https://github.com/qorvexel/app-conf-project-pcpulse/issues/11#issuecomment-7605343129),
включающие добавление pydantic-settings, не изолированный эффект multi-stage.

## Историческая техническая сверка исходного комплекта 5b91d76

Среда выполнения — отдельный облачный Linux-клон, Python 3.11.18,
uv 0.13.13, HEAD c338c72 до документальных правок. Это не Windows n1ftyz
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

Эти lint/secrets-прогоны PCPulse не являются доказательством Docker-запуска Veissez; его отдельные runner-логи приведены ниже.
На прежнем HEAD отсутствие CI в PR №16 было ожидаемо: база feature/ci-pipeline, фильтр workflow — main.
В PR №9 на прежнем 261eb0e CI не было: интеграционный порядок должен обеспечить проверки
после появления workflow, обход Required не используется.

## Новое исправление и повторное ревью №12

[Замечания Veissez к c5b2ec2](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309432093): произвольный int допускал 0/-1; вычисление psycopg давало для 0 значение 130, это не замер ожидания БД. Исправление [1da2bd286a65bfb096d1a5c9a0c14a4310b143d2](https://github.com/qorvexel/app-conf-project-pcpulse/commit/1da2bd286a65bfb096d1a5c9a0c14a4310b143d2) проверено отдельно от кода PR №17.

n1ftyz: [новый Approve](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309663803). Linux/Python 3.11.18, uv 0.13.13, отдельный worktree на 1da2bd2. Команды и фактический вывод:

| Проверка | Результат |
|---|---|
| git rev-parse HEAD | 1da2bd286a65bfb096d1a5c9a0c14a4310b143d2 |
| git diff c5b2ec2..HEAD --name-only | settings.py, README.md, docs/adr/003-configuration.md, docs/environment-schema.md |
| git diff c5b2ec2..HEAD -- pyproject.toml uv.lock main.py Dockerfile compose.yaml | Пусто; зависимости и runtime-конфигурация не изменены |
| uv sync --locked | Успешно, lock не изменён |
| uv run ruff check . | All checks passed! |
| uv run ruff format --check . | 9 files already formatted |
| uv run mypy . | Success: no issues found in 2 source files |
| git diff c5b2ec2..HEAD --check | Пусто, exit 0 |
| subprocess: import main с умолчанием, 1, 3, 30 | Вывод 3/1/3/30, exit 0 |
| subprocess: import main с 0, -1, 31, нечисловой строкой | exit 1; greater_than_equal / less_than_equal / int_parsing; в str(ValidationError) нет input_value/input_type и входного значения |

Тесты импорта запускались через `uv run python` с отдельными процессами `.venv/bin/python`, тестовым DATABASE_URL=postgresql://postgres@127.0.0.1:1/app и очищенным DB_CONNECT_TIMEOUT для проверки default. Сверялся форматированный ValidationError, номера строк traceback не принимались за утечку значения. Все восемь сценариев прошли. Соединения с БД не создавались. Docker в этой облачной среде отсутствует; n1ftyz новый образ здесь не запускал.

[CI 48916324332](https://github.com/qorvexel/app-conf-project-pcpulse/actions/runs/48916324332) для HEAD 1da2bd2: прочитаны логи lint 150444127259 и secrets 150444127371; синтетический merge 996a20d с main, Ruff/format/mypy и Gitleaks/no leaks found успешны. Это результаты Actions, а не собственный запуск n1ftyz.

## Независимые Docker-результаты Veissez

- Исходный c5b2ec2: [ревью](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309432093), [лог 48913870788](https://github.com/Veissez/booknest-api/actions/runs/48913870788/job/150435820671). Workflow явно checkout-ит PCPulse, не BookNest. GitHub-hosted Ubuntu, Docker 29.4.2 / Compose v5.1.3. Сборка без кеша, реальный down -v с контрольной таблицей, /health 200→503→200, dev/prod, appuser, отсутствие uv и локальных .env/.git/venv, кеш зависимостей, все шесть хуков и очистка подтверждены. Пробного коммита в этом запуске не было.
- Исправленный 1da2bd2: [повторный Approve Veissez](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#pullrequestreview-6309662240), [лог 48917180784](https://github.com/Veissez/booknest-api/actions/runs/48917180784/job/150446978679). Прочитан фактический лог: checkout фиксированного SHA; `STARTUP ACCEPTED` для default/1/3/30; `STARTUP REJECTED ... exit=1` для zero/negative/above_max/non_numeric, input_details=hidden, connection=hidden. Обычная сборка и новый проект pcpulse-repeat-48917180784, порт 18012; app/db healthy; `DATABASE 200 -> 503 -> 200; same app Id/StartedAt/RestartCount`; `DEV 200/200/200; PROD 404/404/404; PROD health=200`. Trap удалил тестовые ресурсы, исходники не изменены. Это выполнено Veissez; n1ftyz проверил логи, не присваивая выполнение.

Скан истории: [qorvexel](https://github.com/qorvexel/app-conf-project-pcpulse/pull/12#issuecomment-7639386604) — 38 коммитов указанной ветки; n1ftyz — 38 коммитов отдельного клона; Veissez на исходном runner — 48 коммитов доступных refs полного клона. Во всех трёх no leaks found, диапазоны различны; это не новый полный скан истории 1da2bd2. Первоначальный блокер Docker относится к прежней среде. Повторное ревью исправления №12 выполнено. Документация №17/36f987b одобрена Veissez; синхронизация создаёт новый SHA и требует нового ревью.

## Что осталось PCPulse

| Пункт | Следующее действие | Ответственный / условие |
|---|---|---|
| PR №17 | Повторно рассмотреть актуальный документальный SHA, ссылки, границы веток и план | Veissez; срок не согласован |
| Интеграция №12/9/14/17/16 | Порядок согласован, №12/9/14 слиты; далее синхронизация №17, затем №16 с новыми CI/Approve | Авторы; фактическое состояние и оставшиеся шаги — [план](integration-plan.md) |
| ADR 003/004 | Отдельное решение №16 после зависимостей; статус в этой ветке остаётся «Предложено» | qorvexel и проверяющие; одобрение кода не принимает ADR автоматически |
| Финальный main | Каждый участник проверяет новый SHA из main и публикует собственный результат | qorvexel и n1ftyz; до интеграции не выполнено |
| Процесс №13 | Оценить именно повторную передачу №17 по полям до запроса; прежний вердикт №14 сохранить | Отдельный комментарий после фактического запроса, issue остаётся открыт |
| Встречное ревью | Отдельный результат по проекту другой команды | Не переносить задачи BookNest в PCPulse |
| Практика №6 | Тесты, build/publish и needs по заданию следующего этапа | Здесь не включались; это не дефект lint/secrets |

## Передача №17 и ограничения

Проверяющий — Veissez. Объём — итоговый документальный diff относительно main 2ec4acaf, сохранение исправленного кода и исторических результатов. Источники: исторические Windows-результаты n1ftyz c5b2ec2, runner Veissez c5b2ec2/1da2bd2, собственные проверки импорта 1da2bd2 и применимые проверки документации №17. Актуальный SHA и результат проверок №17 фиксируются в описании до отдельного запроса повторного рассмотрения.

Срок с Veissez не согласован. Исторический блокер полного локального pre-commit n1ftyz — нет Docker/Gitleaks; собственная Windows-среда недоступна для автономного управления. Старые полные хуки на c5b2ec2 не заменяют новый прогон документов. Veissez независимо проверил 36f987b на runner: все шесть хуков, gitleaks dir и статические проверки прошли ([Approve](https://github.com/qorvexel/app-conf-project-pcpulse/pull/17#pullrequestreview-6309726067)). Старый локальный exit 3 этим не переписывается. После синхронизации база меняется на main, ожидаются новый штатный CI и повторное ревью. Состояние согласованного срока не выдумывается.

Исходное описание №17 создано 12.12.2026 01:37:20 UTC (04:37:20 МСК), API created_at=updated_at до этой актуализации; уже содержало Veissez, 5b91d76, объём, источники и блокер срока. В GitHub первоначально не было отдельного запроса-комментария; точное время первой передачи вне GitHub неизвестно. Поздние правки не засчитываются задним числом. Отдельно оценивается новая явно опубликованная передача; прежний вердикт №14 «частично выполнено» не меняется.

## Исторические проверки актуализации №17/36f987b перед публикацией

На том этапе база c338c72, предыдущий HEAD №17 5b91d76. В отдельном Linux worktree Python 3.11.18 / uv 0.13.13 выполнены `uv sync --locked` (31 resolved / 29 installed), `uv run ruff check .` — All checks passed!, `uv run ruff format --check .` — 12 files already formatted, `uv run mypy .` — Success: no issues found in 2 source files. `git diff origin/feature/ci-pipeline --check` — без вывода. Проверен весь diff относительно текущей базы: девять текстовых файлов, runtime/lock/workflow без изменений, статусы ADR сохранены. Новых HTTP-прогонов нет: код не менялся.

`uv tool run pre-commit validate-config` прошёл. В `uv tool run pre-commit run --all-files` пять обычных хуков Passed; Gitleaks не запустился: Executable docker not found. Полный pre-commit не пройден. Старый Windows-прогон шести хуков на c5b2ec2 сюда не засчитывается. Никаких новых контейнеров, пробных ключей или фоновых серверов в этом этапе не создавалось.

## Встречное ревью BookNest

qorvexel завершил повторное внешнее ревью PR №3 на 59aa762d2698426d45c8bc8398ba6918eccccf88:
[Approve](https://github.com/Veissez/booknest-api/pull/3#pullrequestreview-6313041391).
Замечание к инвентаризации 13 замеров устранено; CI lint/secrets успешен.
Ранее выполненные Windows-проверки относятся к 95e0139; новый HTTP/статический
прогон — к d93d156, финальная правка 59aa762 — только приложение А ADR 004.
Это внешнее рассмотрение конкретного PR, не принятие всех практик BookNest,
его ADR или проверка будущего main. Репозиторий BookNest не сливался.
