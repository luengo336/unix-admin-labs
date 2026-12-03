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
