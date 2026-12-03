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
{{file:app/Dockerfile}}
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
{{file:LR2/docker-compose.yml}}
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
{{file:LR2/pgadmin-servers.json}}
```

## 5. Bash-скрипт запуску контейнерів `LR2/run.sh`

```bash
{{file:LR2/run.sh}}
```

## 6. Інші build-скрипти

`app/requirements.txt` (залежності Python):
```
{{file:app/requirements.txt}}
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
