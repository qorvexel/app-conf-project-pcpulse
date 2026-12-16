# Сервер PCPulse

Версия API — **1.3.20**. Сервер принимает замеры клиента, применяет правила анализа и хранит историю в PostgreSQL.

| Файл | За что отвечает |
| --- | --- |
| `prilozhenie_servera.py` | Принимает запросы клиента и возвращает отчёты, историю и настройки. |
| `pravila_analiza.py` | Проверяет замеры, требования игры и совместимость комплектующих. |
| `rangi.py` | Распознаёт модели деталей и сравнивает их по рангу. |
| `katalog.sql` | Содержит каталог процессоров, видеокарт, плат и памяти. |
| `baza_dannyh.py` | Читает и сохраняет данные PostgreSQL. |
| `pokupki.py` | Подбирает варианты для блока «Что купить», распределяет бюджет и формирует ссылки. |
| `igry_steam.py` | Ищет игры и загружает системные требования. |
| `gigachat.py`, `byudzhet_gigachat.py` | Получают дополнительную оценку GigaChat и передают модели правила бюджета. |
| `setevye_zaprosy.py` | Отправляет HTTP-запросы к Steam и GigaChat, разбирает JSON. |
| `chtenie_trebovanii.py` | Читает текст требований и выделяет требуемый объём памяти. |
| `compose.yaml`, `Dockerfile` | Запускают API и PostgreSQL. |
| `testovye_otchety.sql` | Добавляет тестовые записи для выбранной установки. |

## Обновление действующего сервера

Скопируйте новую папку `server` через SFTP в `/tmp/PCPulse_Compact/server`. Выполняйте команды по одной. Перед заменой файлов проверьте, что резервная копия создалась успешно.

```bash
cd /opt/pcpulse-clean/server
docker compose -p pcpulse-clean exec -T db pg_dump -U pcpulse -d pcpulse -Fc > "$HOME/pcpulse-$(date +%Y%m%d-%H%M%S).dump"
cp -a /tmp/PCPulse_Compact/server/. /opt/pcpulse-clean/server/
docker compose -p pcpulse-clean up -d --build --no-deps api
curl -fsS --retry 5 --retry-connrefused http://127.0.0.1:8000/version
```

Ответ должен содержать `1.3.20`. Если порт меняли, используйте порт из `PCPULSE_PORT`.

## Тестовые отчёты

Чтобы добавить примеры для защиты, возьмите `installation_id` из рабочего `config.ini` и подставьте его в команду ниже. Импорт повторно не создаёт те же записи.

```bash
docker compose -p pcpulse-clean exec -T db psql -U pcpulse -d pcpulse -v ON_ERROR_STOP=1 -v installation_id=ВАШ_ID < assets/testovye_otchety.sql
```
