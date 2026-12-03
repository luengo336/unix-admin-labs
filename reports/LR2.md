# Лабораторна робота №2

**Дисципліна:** Адміністрування Unix-подібних операційних систем
**Тема:** Використання контейнерів та мультиконтейнерних середовищ для розгортання клієнт-серверних додатків
**Виконав(ла):** ПІБ, група ____
**Мета:** навчитися контейнерувати та розгортати клієнт-серверні додатки.

Виконано всі рівні: початковий (1–3), середній (4), високий (5–6).

---

## 1. Опис клієнт-серверного додатку

**Notes App** — веб-додаток «Нотатки» (Python, Flask, Gunicorn) з базою даних PostgreSQL.
- Призначення: створення, перегляд та видалення нотаток через браузер або REST API.
- Функції: HTML-інтерфейс (`/`), REST API (`GET/POST /api/notes`), перевірка стану (`/health`), журнал запитів.
- Варіанти використання: персональний нотатник; навчальний приклад додатку «сервер + БД» у контейнерах.

Схема мультиконтейнерного середовища:
```
                 мережа notes-net (bridge)
 Браузер :8080 ─> [notes-web] ──db:5432──> [notes-db  PostgreSQL] <── :5434 (хост)
 Браузер :5050 ─> [notes-pgadmin] ─db:5432─┘
```

## 2. Початковий рівень: контейнеризація та запуск локально

1. Збірка образу: `docker build -t notes-app:1.0 ../app`
2. Запуск контейнера: `docker run -d --name notes-single -p 8090:5000 -e SQLITE_PATH=/tmp/notes.db notes-app:1.0`
3. Або однією командою скрипта: `./run.sh single`, перевірка: `http://localhost:8090`

> **[Скріншот 1]** — `docker build` (успішна збірка)
> **[Скріншот 2]** — `docker images` та `docker ps`
> **[Скріншот 3]** — додаток у браузері `http://localhost:8090`

### Лістинг `app/Dockerfile`

```dockerfile
# Образ веб-додатку Notes App
# Базовий образ — офіційний легкий Python
FROM python:3.12-slim

# Не створювати .pyc і не буферизувати вивід (логи одразу видно в docker logs)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000

WORKDIR /app

# Спочатку лише залежності — цей шар кешується, поки requirements.txt не змінився
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Потім код додатку
COPY app.py .

# Запуск від непривілейованого користувача
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 5000

# Перевірка стану контейнера
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:5000/health').status==200 else 1)"

# Production-сервер Gunicorn, 2 воркери
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:5000", "app:app"]
```

Опис використаних інструкцій:
| Інструкція | Призначення |
|---|---|
| `FROM python:3.12-slim` | базовий легкий образ з Python |
| `ENV` | змінні середовища: вимкнення буферизації виводу, порт |
| `WORKDIR /app` | робочий каталог у контейнері |
| `COPY requirements.txt` + `RUN pip install` | встановлення залежностей окремим шаром (кешування збірки) |
| `COPY app.py` | копіювання коду додатку |
| `RUN useradd` + `USER appuser` | запуск від непривілейованого користувача (безпека) |
| `EXPOSE 5000` | документування порту додатку |
| `HEALTHCHECK` | Docker сам перевіряє, чи відповідає `/health` |
| `CMD gunicorn ...` | команда запуску production-сервера |

## 3. Середній рівень: додаток на хості + БД у контейнері

Команда `./run.sh host`:
1. запускає лише контейнер `notes-db` (PostgreSQL), порт `5434` відкрито на хост;
2. створює віртуальне середовище Python на хості та встановлює залежності;
3. запускає `app.py` на хості зі змінними `DB_HOST=localhost DB_PORT=5434` — додаток на ПК працює з БД у контейнері.

Перевірка: нотатка, додана додатком на хості (`http://localhost:5000`), зберігається в БД контейнера:
```
$ curl -X POST -H "Content-Type: application/json" -d '{"text":"from host app"}' localhost:5000/api/notes
{"status":"created"}
```

> **[Скріншот 4]** — запуск `./run.sh host` та додаток на `http://localhost:5000`

## 4. Високий рівень: docker compose (3 контейнери + мережа)

Команди:
```bash
./run.sh up        # docker compose up -d --build
./run.sh status    # стан, IP-адреси контейнерів у мережі, перевірка зв'язку web -> db
./run.sh logs
./run.sh down
```

Результат `./run.sh status`:
```
NAME            IMAGE                STATUS                  PORTS
notes-db        postgres:16-alpine   Up (healthy)            0.0.0.0:5434->5432/tcp
notes-pgadmin   dpage/pgadmin4:8     Up                      0.0.0.0:5050->80/tcp
notes-web       notes-app:1.0        Up (healthy)            0.0.0.0:8080->5000/tcp

Мережа notes_notes-net:
notes-web -> 172.19.0.4/16
notes-pgadmin -> 172.19.0.3/16
notes-db -> 172.19.0.2/16
Перевірка зв'язку web -> db всередині мережі:
  web бачить db:5432 ✅
{"host":"01fff56bbbd9","status":"ok"}
```

> **[Скріншот 5]** — `./run.sh up`
> **[Скріншот 6]** — `./run.sh status`
> **[Скріншот 7]** — додаток `http://localhost:8080`
> **[Скріншот 8]** — pgAdmin `http://localhost:5050`: сервер notes-db, таблиця `notes` з даними

### Лістинг `LR2/docker-compose.yml`

```yaml
# ЛР2. Мультиконтейнерне середовище:
#   web     — веб-додаток Notes App (Flask + Gunicorn), образ збирається з ../app/Dockerfile
#   db      — сервер БД PostgreSQL, до якого звертається web
#   pgadmin — менеджер БД (веб-інтерфейс для керування PostgreSQL)
# Усі контейнери з'єднані власною мережею notes-net (bridge).
# Контейнери звертаються один до одного за іменами сервісів (DNS Docker): web -> db:5432

name: notes

services:
  db:
    image: postgres:16-alpine
    container_name: notes-db
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${DB_NAME:-notes}
      POSTGRES_USER: ${DB_USER:-notes}
      POSTGRES_PASSWORD: ${DB_PASSWORD:-notes}
    volumes:
      - db-data:/var/lib/postgresql/data      # дані БД зберігаються між перезапусками
    ports:
      - "${DB_HOST_PORT:-5434}:5432"          # відкрито на хост — для середнього рівня (додаток на хості)
    networks:
      - notes-net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${DB_USER:-notes} -d ${DB_NAME:-notes}"]
      interval: 5s
      timeout: 3s
      retries: 10

  web:
    build: ../app
    image: notes-app:1.0
    container_name: notes-web
    restart: unless-stopped
    environment:
      DB_HOST: db                             # ім'я сервісу = DNS-ім'я в мережі notes-net
      DB_PORT: 5432
      DB_NAME: ${DB_NAME:-notes}
      DB_USER: ${DB_USER:-notes}
      DB_PASSWORD: ${DB_PASSWORD:-notes}
    ports:
      - "${WEB_PORT:-8080}:5000"
    depends_on:
      db:
        condition: service_healthy            # web стартує лише коли БД готова
    networks:
      - notes-net

  pgadmin:
    image: dpage/pgadmin4:8
    container_name: notes-pgadmin
    restart: unless-stopped
    environment:
      PGADMIN_DEFAULT_EMAIL: ${PGADMIN_EMAIL:-admin@example.com}
      PGADMIN_DEFAULT_PASSWORD: ${PGADMIN_PASSWORD:-admin}
      PGADMIN_CONFIG_SERVER_MODE: "False"
    volumes:
      - ./pgadmin-servers.json:/pgadmin4/servers.json:ro   # сервер "notes-db" підключено автоматично
    ports:
      - "${PGADMIN_PORT:-5050}:80"
    depends_on:
      - db
    networks:
      - notes-net

networks:
  notes-net:
    driver: bridge

volumes:
  db-data:
```

Опис використаних функцій:
| Елемент | Призначення |
|---|---|
| `services` | три сервіси: `db`, `web`, `pgadmin` |
| `image` / `build` | готовий образ з Docker Hub або збірка з `Dockerfile` |
| `environment` | параметри підключення до БД, облікові дані pgAdmin (значення за замовчуванням через `${VAR:-default}`) |
| `ports` | публікація портів контейнерів на хост |
| `volumes` | іменований том `db-data` для збереження даних БД; файл `servers.json` для автопідключення pgAdmin |
| `networks: notes-net` | власна bridge-мережа; контейнери знаходять один одного за іменем сервісу (вбудований DNS) |
| `healthcheck` | перевірка готовності PostgreSQL (`pg_isready`) |
| `depends_on: condition: service_healthy` | `web` стартує тільки після готовності БД |
| `restart: unless-stopped` | автоматичний перезапуск контейнерів |

### Лістинг `LR2/pgadmin-servers.json`

```json
{
  "Servers": {
    "1": {
      "Name": "notes-db",
      "Group": "Servers",
      "Host": "db",
      "Port": 5432,
      "MaintenanceDB": "notes",
      "Username": "notes",
      "SSLMode": "prefer"
    }
  }
}
```

## 5. Bash-скрипт запуску контейнерів `LR2/run.sh`

```bash
#!/usr/bin/env bash
# =====================================================================
# ЛР2. Скрипт керування контейнерами Notes App.
#
#   ./run.sh single   — початковий рівень: зібрати образ і запустити
#                       ОДИН контейнер з додатком (SQLite всередині)
#   ./run.sh host     — середній рівень: БД у контейнері, а додаток
#                       запускається на хості (Python) і підключається до неї
#   ./run.sh up       — високий рівень: docker compose (web + db + pgadmin)
#   ./run.sh status   — стан контейнерів, мережа, перевірка HTTP
#   ./run.sh logs     — журнали контейнерів
#   ./run.sh down     — зупинити все (дані БД зберігаються)
#   ./run.sh clean    — зупинити все та видалити дані БД
# =====================================================================
set -euo pipefail
export MSYS_NO_PATHCONV=1   # для Git Bash на Windows: не перетворювати шляхи /tmp/... у C:...


cd "$(dirname "${BASH_SOURCE[0]}")"
APP_DIR="../app"
IMAGE="notes-app:1.0"
COMPOSE="docker compose -f docker-compose.yml"

log() { echo -e "\e[36m[run]\e[0m $*"; }

wait_http() {  # wait_http <url> — чекаємо, поки додаток відповість
    for _ in $(seq 1 30); do
        if curl -fs "$1" >/dev/null 2>&1; then log "✅ $1 відповідає"; return 0; fi
        sleep 2
    done
    echo "❌ $1 не відповідає" >&2; return 1
}

command -v docker >/dev/null || { echo "Docker не встановлено"; exit 1; }

case "${1:-}" in
  single)
    log "Збираю образ $IMAGE"
    docker build -t "$IMAGE" "$APP_DIR"
    docker rm -f notes-single >/dev/null 2>&1 || true
    log "Запускаю один контейнер (порт 8090)"
    docker run -d --name notes-single -p 8090:5000 -e SQLITE_PATH=/tmp/notes.db "$IMAGE"
    wait_http http://localhost:8090/health
    log "Відкрийте http://localhost:8090"
    ;;
  host)
    log "Запускаю лише БД у контейнері"
    $COMPOSE up -d db
    log "Встановлюю залежності та запускаю додаток на хості (порт 5000)"
    python3 -m venv .venv-host 2>/dev/null || python -m venv .venv-host
    PY=".venv-host/bin/python"; [ -f "$PY" ] || PY=".venv-host/Scripts/python"   # Linux / Windows
    "$PY" -m pip install --quiet -r "$APP_DIR/requirements.txt"
    log "Додаток на хості -> БД у контейнері (localhost:5434). Ctrl+C — зупинка."
    DB_HOST=localhost DB_PORT=5434 DB_NAME=notes DB_USER=notes DB_PASSWORD=notes \
        "$PY" "$APP_DIR/app.py"
    ;;
  up)
    log "Збираю та запускаю web + db + pgadmin"
    $COMPOSE up -d --build
    wait_http http://localhost:8080/health
    log "Додаток:  http://localhost:8080"
    log "pgAdmin:  http://localhost:5050"
    ;;
  status)
    $COMPOSE ps
    echo; log "Мережа notes_notes-net:"
    docker network inspect notes_notes-net --format '{{range .Containers}}{{.Name}} -> {{.IPv4Address}}{{"\n"}}{{end}}' 2>/dev/null || true
    log "Перевірка зв'язку web -> db всередині мережі:"
    docker exec notes-web python -c "import socket;s=socket.create_connection(('db',5432),3);print('  web бачить db:5432 ✅')" 2>/dev/null || echo "  web не запущено"
    curl -s http://localhost:8080/health && echo
    ;;
  logs)  $COMPOSE logs --tail=50 ;;
  down)  $COMPOSE down; docker rm -f notes-single >/dev/null 2>&1 || true ;;
  clean) $COMPOSE down -v; docker rm -f notes-single >/dev/null 2>&1 || true ;;
  *) sed -n '3,15p' "$0"; exit 1 ;;
esac
```

## 6. Інші build-скрипти

`app/requirements.txt` (залежності Python):
```
flask==3.0.3
gunicorn==22.0.0
psycopg2-binary==2.9.9
```

## 7. Оригінальні функції

- єдиний скрипт `run.sh` для всіх трьох рівнів завдання;
- перевірка зв'язку між контейнерами всередині мережі (`./run.sh status`);
- автоматичне підключення pgAdmin до БД без ручного налаштування;
- `HEALTHCHECK` у образі та очікування готовності БД перед запуском додатку.

## Висновки

Додаток Notes App контейнеризовано (Dockerfile), запущено в окремому контейнері, налагоджено
взаємодію додатку на хості з БД у контейнері, а також розгорнуто мультиконтейнерне середовище
з трьох контейнерів (додаток, PostgreSQL, pgAdmin), що взаємодіють через мережу Docker Compose.
Запуск автоматизовано bash-скриптом. Посилання на GitHub: https://github.com/luengo336/unix-admin-labs.
