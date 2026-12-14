# Доверие к forwarded-заголовкам

На опубликованном fac79ed запрос qorvexel к https://localhost/version/
вернул 307 с Location: http://localhost/version. Это исходная ошибка,
а не результат нового исправления.

В deploy приложение запускается через python -m deploy.start_app после
успешной миграции. Запускатель разрешает IPv4 имени proxy через DNS Compose
и заменяет процесс на Uvicorn с --proxy-headers и --forwarded-allow-ips,
содержащим только этот адрес. При ошибке DNS Uvicorn не запускается.
Доверие ко всем отправителям и статическая подсеть не используются.

Порядок старта: Caddy запускается перед app; приложение также ждёт healthy db.
У Caddy нет собственного healthcheck. Внешняя готовность проверяется через
/health. До запуска app прокси может временно отвечать 502.

IP фиксируется на момент запуска app. После пересоздания Caddy app нужно
перезапустить, чтобы заново разрешить адрес. Зависимость restart: true
помогает при явных операциях Compose, но не означает автоматическое
слежение за IP и не распространяет перезапуск Docker daemon.
После обслуживания прокси нужно проверить /version/ и /health; при смене IP
выполнить compose up -d --no-deps --force-recreate --wait app.

app:8000 не публикуется на хосте. Другие контейнеры с доступом к сети не
включены в список доверенных отправителей. Управление Docker и его DNS
остаётся доверенной административной границей.

Штатный Caddy формирует X-Forwarded-Proto и X-Forwarded-For сам;
доверие входящим forwarded-заголовкам внешних клиентов не включается.

## Проверки

qorvexel лично выполнил проверки на Windows 2026-12-13.
Проверена рабочая ветка fix/proxy-forwarded-headers до коммита,
локальный образ pcpulse-p7-proxy:local. Это не опубликованный GHCR-тег
и не повторный прогон рецензента.

- Ruff и mypy прошли. Для mypy deploy оформлен явным пакетом через
  __init__.py; тест использует совместимые ASGI-типы Uvicorn.
- Четыре целевых теста прошли: передача точного IP в Uvicorn, отказ при
  ошибке DNS, принятие протокола/client IP от доверенного peer и
  игнорирование тех же заголовков от другого peer.
- Docker-сборка и compose config --quiet прошли.
- Отдельный проект pcpulse-p7-proxytest-659b71b5 использовал loopback-порты
  18080/18443. Основной стек на 80/443 не обновлялся.
- Через Caddy GET https://localhost:18443/version/ вернул 307 с
  Location: https://localhost:18443/version.
- Такой же HTTPS Location получен с поддельным X-Forwarded-Proto: http.
- Из другого временного контейнера в той же сети прямой GET
  http://app:8000/version/ с X-Forwarded-Proto: https и поддельным
  X-Forwarded-For вернул 307 с Location: http://app:8000/version.
  Проверка статуса и Location через Python assert прошла.
- Proxy и app явно пересозданы; после этого HTTPS Location сохранился,
  а /health через Caddy вернул 200 и healthy/database ok.
  Отдельное доказательство изменения IP прокси не собиралось.

По Location подтверждена обработка исходного протокола. Обработку client IP
проверяют ASGI-тесты; сквозной Docker-проверкой клиентского IP эти запросы
не считаются. Поддельный X-Forwarded-For был отправлен в отрицательной
пробе, но приложение не выводило полученный client IP.

Исходная ошибка на fac79ed сохранена как история. Исправление проверено
только локально; развёртывание опубликованного исправленного образа,
публичный VPS и внешняя приёмка ещё не подтверждены.

## Источники

- https://uvicorn.dev/settings/
- https://caddyserver.com/docs/caddyfile/directives/reverse_proxy
- https://docs.docker.com/compose/how-tos/startup-order/
- https://docs.docker.com/compose/how-tos/networking/

## Полный локальный прогон

qorvexel, Windows, 2026-12-13: отдельная PostgreSQL, миграция применена; 23 passed in 9.23s, TOTAL 90 / Miss 5 / 94%. Временная БД удалена, DATABASE_URL и переменные пароля очищены.
