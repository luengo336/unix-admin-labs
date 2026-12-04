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
