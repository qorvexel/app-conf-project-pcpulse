# Правила работы в команде

## Git-стратегия

Используем GitHub Flow: `main` — стабильная ветка, для каждого изменения создаём отдельную ветку от актуального `main`. Изменения попадают в `main` через Pull Request после ревью другого участника команды. Постоянной ветки `develop` нет.

Схема: `main` → рабочая ветка → PR в `main` → ревью → слияние в `main`.

Перед созданием ветки обновляем локальный `main`:

```bash
git checkout main
git pull origin main
git checkout -b feature/version-endpoint
```

### Ветвление

- `feature/<название>` — новая функциональность.
- `bugfix/<название>` — исправление ошибки.
- `docs/<название>` — документация.
- `chore/<название>` — настройка проекта и служебные задачи.

Примеры: `feature/version-endpoint`, `bugfix/health-response`, `docs/contributing-rules`, `chore/ci-setup`.

### Коммиты

Используем [Conventional Commits](https://www.conventionalcommits.org/): `тип: краткое описание`. Тип показывает назначение изменения.

- `feat:` новая функция.
- `fix:` исправление ошибки.
- `docs:` изменения в документации.
- `style:` форматирование кода без изменения поведения.
- `refactor:` переработка кода без изменения поведения.
- `test:` добавление или изменение тестов.
- `chore:` настройка проекта и служебные задачи.

Примеры из истории репозитория, проверенные по `git log`:

- `feat: add initial FastAPI application with health check` — `6c40627`.
- `docs: add pull request template` — `b182259`.

## Code Review

Каждый PR требует минимум одного approval от другого участника команды. Описание PR заполняем по шаблону `.github/pull_request_template.md`: что сделано, тип изменения, как проверить и ожидаемый результат.

### Регламент code review

- Автор назначает ревьюером другого участника команды. Собственный PR одобрять нельзя.
- Ревьюер даёт первый ответ в течение 24 часов.
- Автор отвечает на каждое замечание правкой или аргументом.
- Обсуждение сокомандника закрывает тот, кто оставил замечание.
- Обсуждение внешнего ревьюера закрывает автор после подтверждения исправления этим ревьюером или его Approve.
- После двух кругов Request changes без согласия вопрос обсуждается на встрече команды.
- Ревьюер проверяет стиль кода, архитектуру и тесты, если они есть.
- Автор сливает свой PR после approval и выполнения правил защиты `main`.

### Передача на внешнее ревью

По [ретроспективе №13](https://github.com/qorvexel/app-conf-project-pcpulse/issues/13) до передачи PR автор записывает в описании:

- назначенного проверяющего, проверяемый SHA и границы проверки;
- среду или источник результатов: для workflow — логи Actions, для независимой контейнерной проверки — компьютер или отдельный runner с работающим Docker под управлением проверяющего;
- согласованный срок либо конкретный блокер, если срок или среда недоступны.

Ответственный за согласование — qorvexel. После проверки добавляется ссылка на результат. Поздняя правка описания не доказывает предварительное соблюдение условия. На PR №14 вердикт «частично выполнено» сохраняется; наличие этого регламента само по себе не подтверждает улучшение на следующем PR.

### Критерии approval

- Чек-лист автора полностью заполнен: выполненные проверки отмечены, для неприменимых пунктов указана причина без отметки о выполнении.
- Название ветки соответствует правилам ветвления.
- Сообщения всех коммитов соответствуют Conventional Commits.
- В diff отсутствуют секреты и файлы `.env`.
- Локальная проверка по разделу PR «Как проверить» даёт заявленный результат.
- На замечания предыдущих кругов даны ответы, обсуждения закрыты.

Если хотя бы одно условие не выполнено, ревьюер оставляет Request changes с конкретной причиной.

### Разрешение конфликтов в коде

Конфликт Git разрешает автор своей ветки. Он получает актуальный `main`, объединяет его со своей веткой и вручную сохраняет нужные изменения обеих сторон. После правок удаляет строки-маркеры `<<<<<<<`, `=======` и `>>>>>>>`, проверяет diff и результат работы.

Пример для ветки `docs/contributing-rules` и конфликта в `CONTRIBUTING.md`. Для другой задачи подставляем свою ветку и добавляем только исправленные файлы.

```bash
git checkout docs/contributing-rules
git fetch origin
git merge origin/main
# Исправить конфликты в CONTRIBUTING.md и удалить маркеры.
git diff
git add CONTRIBUTING.md
git diff --cached
git commit -m "chore: resolve merge conflicts"
git push origin docs/contributing-rules
```

После новых коммитов нужно повторное ревью: прежнее одобрение сбрасывается. Force push не используем.

## Защита ветки

Для `main` настроено правило `protect-main`:

| Настройка | Значение |
|---|---|
| Enforcement status | Active |
| Целевая ветка | main |
| Bypass list | Пуст |
| Restrict deletions | Включено |
| Block force pushes | Включено |
| Require a pull request before merging | Включено |
| Required approvals | 1 |
| Dismiss stale pull request approvals when new commits are pushed | Включено |
| Require conversation resolution before merging | Включено |
| Require linear history | Выключено |
| Require status checks to pass | Включено: `lint`, `secrets` (GitHub Actions) |

В настройках репозитория `Automatically delete head branches` включено.

`Restrict deletions` включено, но удаление default-ветки `main` экспериментом не проверяется.

Проверки прямого push и force push выполнены под `n1ftyz` в отдельном временном клоне. Обе отправки отклонены. После проверок клон восстановлен: `main` и `origin/main` указывают на `354d30a`, рабочее дерево чистое, тестовые коммиты в удалённую историю не попали.

Прямой push (`git push origin main`), полученный текст отказа:

```text
remote: error: GH013: Repository rule violations found for refs/heads/main.
remote: Review all repository rules at https://github.com/qorvexel/app-conf-project-pcpulse/rules?ref=refs%2Fheads%2Fmain
remote:
remote: - Changes must be made through a pull request.
remote:
To https://github.com/qorvexel/app-conf-project-pcpulse.git
 ! [remote rejected] main -> main (push declined due to repository rule violations)
error: failed to push some refs to 'https://github.com/qorvexel/app-conf-project-pcpulse.git'
```

Force push (`git push --force origin main`), полученный текст отказа:

```text
remote: error: GH013: Repository rule violations found for refs/heads/main.
remote: Review all repository rules at https://github.com/qorvexel/app-conf-project-pcpulse/rules?ref=refs%2Fheads%2Fmain
remote:
remote: - Cannot force-push to this branch
remote:
remote: - Changes must be made through a pull request.
remote:
To https://github.com/qorvexel/app-conf-project-pcpulse.git
 ! [remote rejected] main -> main (push declined due to repository rule violations)
error: failed to push some refs to 'https://github.com/qorvexel/app-conf-project-pcpulse.git'
```

- Require status checks to pass — включено (практика №5, 2026-12-11): обязательные проверки `lint` и `secrets` — джобы workflow `.github/workflows/ci.yml`, источник GitHub Actions. Require branches to be up to date before merging не отмечено. Обязательные `test` и `build` добавятся на практике №6.

## Как запустить линтеры локально

Те же проверки, что джоб `lint` в CI. После `uv sync --locked` запускайте перед push:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy .
```

В Windows PowerShell, если uv не в PATH, используйте `py -m uv` вместо `uv`.

Замечания формата исправляет `uv run ruff format .` — затем отдельный коммит `style:`.
Для Pydantic Settings подключён плагин `pydantic.mypy` в `pyproject.toml`.
CI устанавливает dev-зависимости из `uv.lock`; версия Python — из `.python-version`.

Джоб `secrets` отдельно запускает gitleaks 8.28.0 по текущим файлам:
`docker run --rm -v "$PWD:/repo:ro" -w /repo zricethezav/gitleaks:v8.28.0 dir . --redact --no-banner --no-color -v`.
В PowerShell для тома используйте `-v "${PWD}:/repo:ro"`.
Полная история в CI не сканируется; для её проверки нужен отдельный запуск.
Локальный pre-commit из практики №4 сохраняется без изменений.

## Как запустить тесты

TODO (модуль 3): тестов пока нет, раздел появится вместе с ними.

## Встречи команды

- Частота: перед каждой практикой и после её завершения
- Канал связи: [GitHub Issues](https://github.com/qorvexel/app-conf-project-pcpulse/issues) и обсуждения PR
- Время ответа на сообщения: в течение 24 часов

## Разрешение конфликтов

1. Обсуждение в команде
2. Голосование (большинство голосов)
3. Если не можем решить — обращаемся к преподавателю

## Контакты

- Судец-Ребров Арсений — [@qorvexel](https://github.com/qorvexel), тимлид и Tech Lead.
- Чувильчиков Кирилл — [@n1ftyz](https://github.com/n1ftyz), разработчик.
- Канал общения — [Issues](https://github.com/qorvexel/app-conf-project-pcpulse/issues) и [обсуждения PR](https://github.com/qorvexel/app-conf-project-pcpulse/pulls) этого репозитория.
- Срок ответа — 24 часа.

