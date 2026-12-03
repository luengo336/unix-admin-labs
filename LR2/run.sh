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
