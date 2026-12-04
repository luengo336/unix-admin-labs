# Лабораторна робота №1

**Дисципліна:** Адміністрування Unix-подібних операційних систем
**Тема:** Використання середовища Linux для організації розміщення веб-проекту
**Виконав:** Лук'янчук Олексій Валерійович, група ІТШІз-23-1
**Мета:** написати bash-сценарій для автоматизованого розміщення веб-проекту в ОС Linux.

---

## Розділ 1. Bash-скрипт за індивідуальним завданням (варіант №4)

**Завдання:** отримати рекурсивний список файлів, що мають довгі імена (більше заданого числа),
відсортувати за повним іменем (з повним шляхом, починаючи з `/`) та вивести список одночасно на
екран і у файл. Параметри: директорія пошуку та натуральне число — мінімальна довжина імені.
Інструменти: `for`, `find`, готовий список файлів, `tee`.

### 1.1 Алгоритм роботи скрипта

1. Перевірка кількості параметрів, існування директорії, того, що друге значення — натуральне число (інакше — повідомлення про помилку та код виходу 1/2/3).
2. Перетворення шляху у абсолютний (`cd "$DIR" && pwd`), щоб усі імена починались з `/`.
3. `find "$ABS_DIR" -type f` формує **готовий список файлів** у тимчасовому файлі (`mktemp`).
4. Цикл `for` перебирає список; `basename` виділяє ім'я, `${#name}` — його довжину; підходящі шляхи накопичуються.
5. `sort` сортує за повним іменем; результат через `tee` одночасно виводиться на екран і у файл.
6. `trap ... EXIT` прибирає тимчасові файли. `IFS=$'\n'` дозволяє коректно обробляти імена з пробілами.

### 1.2 Лістинг `LR1/long_names.sh`

```bash
#!/usr/bin/env bash
# =====================================================================
# ЛР1, варіант №4.
# Рекурсивний пошук файлів з довгими іменами (довжина імені > N),
# сортування за повним шляхом (від /) та одночасний вивід
# на екран і у файл (tee).
#
# Використання:  ./long_names.sh <директорія> <мін_довжина> [файл_звіту]
# Приклад:       ./long_names.sh /usr/share 25 result.txt
# =====================================================================

set -u

usage() {
    echo "Використання: $0 <директорія> <натуральне_число> [файл_звіту]" >&2
    exit 1
}

# ---- перевірка параметрів ----
[ $# -lt 2 ] && usage

DIR="$1"
MINLEN="$2"
OUT="${3:-long_names_$(date +%Y%m%d_%H%M%S).txt}"

if [ ! -d "$DIR" ]; then
    echo "Помилка: '$DIR' не є директорією або не існує" >&2
    exit 2
fi

if ! [[ "$MINLEN" =~ ^[1-9][0-9]*$ ]]; then
    echo "Помилка: '$MINLEN' не є натуральним числом" >&2
    exit 3
fi

# Абсолютний шлях директорії (щоб повні імена починались з /)
ABS_DIR="$(cd "$DIR" && pwd)"

# ---- 1. отримуємо готовий список усіх файлів (find) ----
TMP_LIST="$(mktemp)"
trap 'rm -f "$TMP_LIST" "$TMP_LIST.res"' EXIT
find "$ABS_DIR" -type f 2>/dev/null > "$TMP_LIST"

# ---- 2. перебираємо список у циклі for, відбираємо довгі імена ----
COUNT=0
IFS=$'\n'                       # щоб імена з пробілами не ламались
for path in $(cat "$TMP_LIST"); do
    name="$(basename "$path")"
    if [ "${#name}" -gt "$MINLEN" ]; then
        echo "$path" >> "$TMP_LIST.res"
        COUNT=$((COUNT + 1))
    fi
done
unset IFS

# ---- 3. сортування за повним іменем + вивід на екран і у файл (tee) ----
{
    echo "Пошук у: $ABS_DIR"
    echo "Мінімальна довжина імені: > $MINLEN символів"
    echo "Дата: $(date '+%Y-%m-%d %H:%M:%S')"
    echo "-----------------------------------------------"
    if [ "$COUNT" -gt 0 ]; then
        sort "$TMP_LIST.res"
    else
        echo "(файлів з іменем довше $MINLEN символів не знайдено)"
    fi
    echo "-----------------------------------------------"
    echo "Знайдено файлів: $COUNT"
} | tee "$OUT"

# PIPESTATUS[1] — код завершення tee: перевіряємо, що файл справді записано
if [ "${PIPESTATUS[1]}" -ne 0 ]; then
    echo "Помилка: не вдалося записати файл '$OUT'" >&2
    exit 4
fi
echo "Результат також збережено у файл: $(realpath "$OUT" 2>/dev/null || echo "$OUT")"
```

### 1.3 Результати виконання

Результати виконання скрипта з коректними та помилковими параметрами наведено на рис. 1.1–1.3.

![Рис. 1.1 — виконання скрипта з коректними параметрами](screenshots/LR1/01_long_names.png)
![Рис. 1.2 — реакція на помилкові параметри](screenshots/LR1/02_errors.png)
![Рис. 1.3 — вміст файлу-результату (`cat result.txt`)](screenshots/LR1/03_result_file.png)

---

## Розділ 2. Налаштування сервера та розгортання додатку

### 2.1 Опис тестового проекту

**Notes App** — клієнт-серверний веб-додаток «Нотатки» на Python (Flask).
Клієнт — браузер (HTML-сторінка з формою), сервер — Flask-додаток під керуванням Gunicorn.

Функції:
- перегляд списку нотаток, додавання та видалення через веб-інтерфейс;
- REST API: `GET/POST /api/notes` (JSON);
- `GET /health` — перевірка стану сервера та БД;
- зберігання даних у SQLite (у ЛР2/ЛР3 — у PostgreSQL).

Варіанти використання: персональний список справ, демонстрація розгортання веб-додатку на Linux.

### 2.2 Архітектура розгортання

```
Браузер ──HTTP:80──> Nginx (reverse proxy) ──> Gunicorn 127.0.0.1:8000 ──> Flask app ──> SQLite
```

- **Nginx** — веб-сервер, приймає запити на порту 80 та проксіює їх додатку;
- **Gunicorn** — WSGI-сервер додатку (2 процеси-воркери);
- **systemd** — запускає додаток як сервіс Linux (автозапуск, перезапуск при збої).

### 2.3 Послідовність налаштування сервера та розгортання

1. Встановлення Nginx, Python 3, venv: `sudo ./deploy.sh install` (`apt-get install nginx python3 python3-venv`).
2. Копіювання файлів додатку у `/opt/notes-app`.
3. Створення віртуального середовища Python і встановлення залежностей з `requirements.txt`.
4. Призначення власника `www-data` для каталогу додатку та журналів.
5. Створення systemd-сервісу `/etc/systemd/system/notes-app.service`.
6. Створення конфігурації Nginx `/etc/nginx/sites-available/notes-app` (reverse proxy), посилання у `sites-enabled`, перевірка `nginx -t`.
7. Запуск сервісу та перезапуск Nginx, перевірка `curl http://localhost/health`.
8. Згортання: `sudo ./deploy.sh undeploy` — зупинка сервісу, видалення конфігурацій та файлів.

Команди:
```bash
git clone https://github.com/luengo336/unix-admin-labs.git && cd Unix-admin-labs/LR1
chmod +x deploy.sh
sudo ./deploy.sh all        # install + deploy
sudo ./deploy.sh status
sudo ./deploy.sh undeploy
```

![Рис. 1.4 — виконання `sudo ./deploy.sh all`](screenshots/LR1/04_deploy.png)
![Рис. 1.5 — `sudo ./deploy.sh status` (Nginx та сервіс працюють)](screenshots/LR1/05_status.png)
![Рис. 1.6 — UI додатку у браузері `http://localhost/` з кількома нотатками](screenshots/LR1/06_ui.png)
![Рис. 1.7 — `sudo ./deploy.sh undeploy`](screenshots/LR1/07_undeploy.png)

### 2.4 Лістинг скрипта розгортання `LR1/deploy.sh`

```bash
#!/usr/bin/env bash
# =====================================================================
# ЛР1, розділ 2. Автоматичне розгортання / згортання (deploy / undeploy)
# веб-додатку "Notes App" на Linux (Ubuntu/Debian).
#
# Схема:  браузер -> Nginx (порт 80) -> Gunicorn (127.0.0.1:8000) -> Flask-додаток
#
# Використання (від root або через sudo):
#   sudo ./deploy.sh install    — встановити Nginx, Python та залежності
#   sudo ./deploy.sh deploy     — розгорнути додаток і запустити сервер
#   sudo ./deploy.sh status     — стан сервера та додатку
#   sudo ./deploy.sh restart    — перезапуск
#   sudo ./deploy.sh undeploy   — згорнути (видалити) додаток
#   sudo ./deploy.sh all        — install + deploy
#
# Змінні середовища (необов'язково):
#   APP_SRC  — звідки брати код додатку (за замовчуванням ../app)
#   APP_DIR  — куди розгортати (за замовчуванням /opt/notes-app)
# =====================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_NAME="notes-app"
APP_SRC="${APP_SRC:-$SCRIPT_DIR/../app}"
APP_DIR="${APP_DIR:-/opt/$APP_NAME}"
APP_PORT=8000
NGINX_SITE="/etc/nginx/sites-available/$APP_NAME"
SERVICE_FILE="/etc/systemd/system/$APP_NAME.service"
PID_FILE="/run/$APP_NAME.pid"
LOG_DIR="/var/log/$APP_NAME"

log()  { echo -e "\e[32m[deploy]\e[0m $*"; }
err()  { echo -e "\e[31m[error]\e[0m $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || err "Запустіть скрипт від root: sudo $0 $*"

# Чи є systemd (на звичайному сервері — так; у Docker/WSL без systemd — ні)
has_systemd() { [ -d /run/systemd/system ]; }

install_server() {
    log "Оновлення пакетів та встановлення Nginx, Python..."
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -y
    apt-get install -y nginx python3 python3-venv python3-pip curl
    log "Nginx версія: $(nginx -v 2>&1)"
}

start_app() {
    if has_systemd; then
        systemctl daemon-reload
        systemctl enable --now "$APP_NAME"
        systemctl restart nginx
    else
        log "systemd не знайдено — запускаю gunicorn у фоні (nohup)"
        stop_app || true
        cd "$APP_DIR"
        nohup "$APP_DIR/venv/bin/gunicorn" -w 2 -b 127.0.0.1:$APP_PORT app:app \
            --pid "$PID_FILE" >> "$LOG_DIR/app.log" 2>&1 &
        sleep 2
        nginx -t && (pgrep -x nginx >/dev/null && nginx -s reload || nginx)
    fi
}

stop_app() {
    if has_systemd; then
        systemctl stop "$APP_NAME" 2>/dev/null || true
    elif [ -f "$PID_FILE" ]; then
        kill "$(cat "$PID_FILE")" 2>/dev/null || true
        rm -f "$PID_FILE"
    fi
}

deploy() {
    command -v nginx >/dev/null || err "Nginx не встановлено. Спочатку: sudo $0 install"
    [ -f "$APP_SRC/app.py" ] || err "Не знайдено код додатку у $APP_SRC"

    log "1. Копіювання файлів додатку у $APP_DIR"
    mkdir -p "$APP_DIR" "$LOG_DIR"
    cp "$APP_SRC/app.py" "$APP_SRC/requirements.txt" "$APP_DIR/"

    log "2. Створення віртуального середовища Python та встановлення залежностей"
    [ -d "$APP_DIR/venv" ] || python3 -m venv "$APP_DIR/venv"
    "$APP_DIR/venv/bin/pip" install --quiet --upgrade pip
    "$APP_DIR/venv/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

    log "3. Налаштування прав (користувач www-data)"
    chown -R www-data:www-data "$APP_DIR" "$LOG_DIR"

    log "4. Створення systemd-сервісу $SERVICE_FILE"
    cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=Notes App (Flask + Gunicorn)
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=$APP_DIR
Environment=SQLITE_PATH=$APP_DIR/notes.db
ExecStart=$APP_DIR/venv/bin/gunicorn -w 2 -b 127.0.0.1:$APP_PORT app:app
Restart=always
StandardOutput=append:$LOG_DIR/app.log
StandardError=append:$LOG_DIR/app.log

[Install]
WantedBy=multi-user.target
EOF

    log "5. Конфігурація Nginx (reverse proxy :80 -> :$APP_PORT)"
    cat > "$NGINX_SITE" <<EOF
server {
    listen 80;
    server_name _;
    access_log /var/log/nginx/$APP_NAME.access.log;

    location / {
        proxy_pass http://127.0.0.1:$APP_PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
EOF
    ln -sf "$NGINX_SITE" "/etc/nginx/sites-enabled/$APP_NAME"
    rm -f /etc/nginx/sites-enabled/default
    nginx -t

    log "6. Запуск додатку та сервера"
    start_app

    sleep 2
    if curl -fs http://localhost/health >/dev/null; then
        log "✅ Додаток розгорнуто: http://localhost/"
    else
        err "Додаток не відповідає. Дивіться журнал: $LOG_DIR/app.log"
    fi
}

undeploy() {
    log "Зупинка та видалення додатку"
    stop_app
    if has_systemd; then
        systemctl disable "$APP_NAME" 2>/dev/null || true
        rm -f "$SERVICE_FILE"
        systemctl daemon-reload
    fi
    rm -f "/etc/nginx/sites-enabled/$APP_NAME" "$NGINX_SITE"
    if has_systemd; then systemctl reload nginx || true; else nginx -s reload 2>/dev/null || true; fi
    rm -rf "$APP_DIR"
    log "✅ Додаток згорнуто (журнали залишено у $LOG_DIR)"
}

status() {
    echo "--- Nginx ---"
    if has_systemd; then systemctl --no-pager status nginx | head -5; else pgrep -a nginx || echo "не запущено"; fi
    echo "--- $APP_NAME ---"
    if has_systemd; then systemctl --no-pager status "$APP_NAME" | head -5
    else pgrep -af gunicorn || echo "не запущено"; fi
    echo "--- Перевірка HTTP ---"
    curl -s http://localhost/health || echo "недоступний"
    echo
}

case "${1:-}" in
    install)  install_server ;;
    deploy)   deploy ;;
    undeploy) undeploy ;;
    restart)  stop_app; start_app; status ;;
    status)   status ;;
    all)      install_server; deploy ;;
    *) echo "Використання: sudo $0 {install|deploy|undeploy|restart|status|all}"; exit 1 ;;
esac
```

### 2.5 Лістинг додатку `app/app.py`

```python
"""
Notes App — простий клієнт-серверний веб-додаток "Нотатки".

Функції:
  GET  /            — HTML-сторінка зі списком нотаток і формою додавання
  POST /notes       — додати нотатку (з форми)
  POST /notes/<id>/delete — видалити нотатку
  GET  /api/notes   — список нотаток у JSON (REST API)
  POST /api/notes   — додати нотатку через JSON {"text": "..."}
  GET  /health      — перевірка стану (для Docker / Kubernetes)

Сховище:
  - якщо задано змінну DB_HOST  -> PostgreSQL (ЛР2, ЛР3)
  - інакше                      -> SQLite-файл (ЛР1)
"""
import os
import socket
import sqlite3
import time
from datetime import datetime

from flask import Flask, jsonify, redirect, render_template_string, request

app = Flask(__name__)
app.json.ensure_ascii = False  # кирилиця в JSON без \uXXXX

DB_HOST = os.getenv("DB_HOST")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "notes")
DB_USER = os.getenv("DB_USER", "notes")
DB_PASSWORD = os.getenv("DB_PASSWORD", "notes")
SQLITE_PATH = os.getenv("SQLITE_PATH", os.path.join(os.path.dirname(__file__), "notes.db"))
LOG_FILE = os.getenv("LOG_FILE")  # якщо задано — пишемо журнал запитів у файл (ЛР3, volume)

USE_PG = bool(DB_HOST)
PH = "%s" if USE_PG else "?"  # плейсхолдер параметрів SQL


def get_conn():
    if USE_PG:
        import psycopg2
        return psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                                user=DB_USER, password=DB_PASSWORD, connect_timeout=3)
    return sqlite3.connect(SQLITE_PATH)


def init_db(retries=30):
    """Створює таблицю. Для PostgreSQL чекає, поки БД запуститься."""
    ddl = ("CREATE TABLE IF NOT EXISTS notes (id SERIAL PRIMARY KEY, text TEXT NOT NULL, "
           "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)") if USE_PG else \
          ("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, "
           "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    for attempt in range(1, retries + 1):
        try:
            conn = get_conn()
            cur = conn.cursor()
            cur.execute(ddl)
            conn.commit()
            conn.close()
            return
        except Exception as exc:  # БД ще не готова
            print(f"[init_db] спроба {attempt}/{retries}: {exc}", flush=True)
            time.sleep(2)
    raise RuntimeError("База даних недоступна")


def log_request(msg):
    line = f"{datetime.now().isoformat(timespec='seconds')} {socket.gethostname()} {msg}"
    print(line, flush=True)
    if LOG_FILE:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def fetch_notes():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, text, created_at FROM notes ORDER BY id DESC")
    rows = cur.fetchall()
    conn.close()
    return [{"id": r[0], "text": r[1], "created_at": str(r[2])} for r in rows]


def add_note(text):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(f"INSERT INTO notes (text) VALUES ({PH})", (text,))
    conn.commit()
    conn.close()


PAGE = """<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><title>Notes App</title>
<style>
 body{font-family:system-ui,Arial;max-width:720px;margin:40px auto;padding:0 16px;background:#f5f6fa;color:#222}
 h1{margin-bottom:4px} .meta{color:#666;font-size:13px;margin-bottom:24px}
 form.add{display:flex;gap:8px;margin-bottom:24px} input[type=text]{flex:1;padding:10px;border:1px solid #ccc;border-radius:6px}
 button{padding:10px 16px;border:0;border-radius:6px;background:#3b5bdb;color:#fff;cursor:pointer}
 ul{list-style:none;padding:0} li{background:#fff;padding:12px 14px;margin-bottom:8px;border-radius:6px;display:flex;justify-content:space-between;align-items:center;box-shadow:0 1px 2px rgba(0,0,0,.06)}
 small{color:#888} .del{background:#e03131;padding:6px 10px}
</style></head><body>
<h1>📝 Notes App</h1>
<div class="meta">Сервер: <b>{{ host }}</b> · Сховище: <b>{{ storage }}</b> · Нотаток: {{ notes|length }}</div>
<form class="add" method="post" action="/notes">
  <input type="text" name="text" placeholder="Нова нотатка..." required>
  <button type="submit">Додати</button>
</form>
<ul>
{% for n in notes %}
  <li><span>{{ n.text }}<br><small>#{{ n.id }} · {{ n.created_at }}</small></span>
  <form method="post" action="/notes/{{ n.id }}/delete"><button class="del">✕</button></form></li>
{% else %}<li><i>Поки що немає нотаток</i></li>{% endfor %}
</ul>
</body></html>"""


@app.route("/")
def index():
    log_request("GET /")
    storage = f"PostgreSQL ({DB_HOST})" if USE_PG else "SQLite"
    return render_template_string(PAGE, notes=fetch_notes(), host=socket.gethostname(), storage=storage)


@app.route("/notes", methods=["POST"])
def create_note_form():
    text = request.form.get("text", "").strip()
    if text:
        add_note(text)
        log_request(f"POST /notes '{text}'")
    return redirect("/")


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
def delete_note(note_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(f"DELETE FROM notes WHERE id = {PH}", (note_id,))
    conn.commit()
    conn.close()
    log_request(f"DELETE note {note_id}")
    return redirect("/")


@app.route("/api/notes", methods=["GET", "POST"])
def api_notes():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        text = str(data.get("text", "")).strip()
        if not text:
            return jsonify({"error": "field 'text' is required"}), 400
        add_note(text)
        log_request(f"POST /api/notes '{text}'")
        return jsonify({"status": "created"}), 201
    log_request("GET /api/notes")
    return jsonify(fetch_notes())


@app.route("/health")
def health():
    try:
        conn = get_conn()
        conn.cursor().execute("SELECT 1")
        conn.close()
        return jsonify({"status": "ok", "host": socket.gethostname()})
    except Exception as exc:
        return jsonify({"status": "db_error", "error": str(exc)}), 503


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
```

---

## Висновки

У ході роботи написано bash-скрипт рекурсивного пошуку файлів з довгими іменами з використанням
`find`, `for`, `sort` та `tee`, з обробкою помилкових параметрів. Розгорнуто веб-сервер Nginx та
клієнт-серверний додаток Notes App; процес розгортання/згортання повністю автоматизовано
bash-скриптом `deploy.sh` (встановлення пакетів, systemd-сервіс, reverse proxy, перевірка роботи).
Код проекту та скрипти розміщено на GitHub: https://github.com/luengo336/unix-admin-labs.
