"""Відео ЛР2 (Docker / Docker Compose), команди виконуються в bash на ПК з Docker Desktop."""
import re, subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shots"))
from shot import sh, ROOT, BASH, OUT  # noqa: E402
from recorder import Recorder, STUDENT, GROUP  # noqa: E402

D = ROOT / "LR2"
P = "student@pc:~/unix-admin-labs/LR2$"
T = "bash — ~/unix-admin-labs/LR2 (Docker Desktop)"
x = lambda cmd: sh(cmd, cwd=D)


def wait(url, n=90):
    for _ in range(n):
        try:
            urllib.request.urlopen(url, timeout=2); return
        except Exception:
            time.sleep(2)
    raise RuntimeError(url)


def add_notes(p, url, notes):
    p.goto(url, wait_until="networkidle"); p.wait_for_timeout(1200)
    for t in notes:
        p.click("input[name=text]"); p.keyboard.type(t, delay=55); p.wait_for_timeout(300)
        p.click("button[type=submit]"); p.wait_for_load_state("networkidle"); p.wait_for_timeout(1200)


x("./run.sh clean")
r = Recorder("ЛР2_відео", HERE / "out")

r.card("Лабораторна робота №2", "Використання контейнерів та мультиконтейнерних середовищ для розгортання клієнт-серверних додатків",
       [STUDENT, f"група {GROUP}"],
       f"Мене звати Олексій Лук'янчук, група {GROUP}. Лабораторна робота номер два: контейнеризація "
       "клієнт-серверного додатку. Виконано всі рівні: один контейнер, взаємодія додатку на хості з базою даних "
       "у контейнері, і docker compose з трьох контейнерів.")

r.term(T, P, [("cat ../app/Dockerfile", x("cat ../app/Dockerfile"))],
       "Почну з Dockerfile мого додатку. Базовий образ — python три дванадцять slim. Спочатку окремим шаром "
       "встановлюються залежності, щоб збірка кешувалась, потім копіюється код. Додаток працює від звичайного "
       "користувача, є перевірка стану HEALTHCHECK, а запускається він через сервер Gunicorn.",
       max_lines=40, ms_per_output=6000)

single = x("./run.sh single 2>&1")
r.term(T, P, [("./run.sh single", single),
              ("docker ps --filter name=notes-single",
               x("docker ps --filter name=notes-single --format 'table {{.Image}}\\t{{.Status}}\\t{{.Ports}}'"))],
       "Початковий рівень. Скрипт run точка sh з параметром single збирає образ notes-app і запускає з нього один "
       "контейнер на порту вісімдесят дев'яносто. Команда docker ps показує, що контейнер працює.",
       max_lines=30, ms_per_output=5000)

r.web("Відкриваю додаток з контейнера в браузері і додаю нотатку. Тут дані зберігаються всередині самого контейнера.",
      lambda p: add_notes(p, "http://localhost:8090/", ["Нотатка з контейнера"]))
x("docker rm -f notes-single")

# --- середній рівень ---
log_path = HERE / "out" / "host.log"
log = open(log_path, "wb")
proc = subprocess.Popen([BASH, "-lc", "./run.sh host"], cwd=D, stdout=log, stderr=subprocess.STDOUT,
                        env={**__import__("os").environ, "MSYS_NO_PATHCONV": "1"})
wait("http://localhost:5000/health", 150)
time.sleep(1)
host_out = log_path.read_text("utf-8", "replace").strip()
host_out = "\n".join(l for l in host_out.split("\n") if "[notice]" not in l)
r.term(T, P, [("./run.sh host", host_out)],
       "Середній рівень. Тепер база даних PostgreSQL запускається в контейнері, а сам додаток — прямо на моєму "
       "комп'ютері, у віртуальному середовищі Python. Він підключається до бази в контейнері через порт п'ять "
       "тисяч чотириста тридцять чотири.", max_lines=30, ms_per_output=4000)
r.web("Додаток на хості відкривається на порту п'ять тисяч. Додаю нотатку — вона записується в базу даних, "
      "яка працює в контейнері.",
      lambda p: add_notes(p, "http://localhost:5000/", ["Нотатка з додатку на хості"]))
subprocess.run(["powershell", "-NoProfile", "-Command",
                "Get-NetTCPConnection -LocalPort 5000 -State Listen -EA SilentlyContinue | "
                "% { Stop-Process -Id $_.OwningProcess -Force }"], capture_output=True)
proc.kill(); log.close(); log_path.unlink()

# --- високий рівень ---
r.term(T, P, [("cat docker-compose.yml", x("cat docker-compose.yml"))],
       "Високий рівень — docker compose. У файлі три сервіси: web — мій додаток, db — PostgreSQL, і pgadmin — "
       "менеджер бази даних. Усі вони в одній мережі notes-net і звертаються один до одного за іменами сервісів. "
       "Дані бази зберігаються в томі db-data. Завдяки healthcheck і depends_on додаток стартує тільки тоді, "
       "коли база готова.", max_lines=90, ms_per_output=10000)

up = x("./run.sh up 2>&1 | grep -v '^#' | grep -v '^\\s*$'")
r.term(T, P, [("./run.sh up", up)],
       "Запускаю все однією командою run точка sh up. Docker compose збирає образ і піднімає три контейнери, "
       "а скрипт чекає, поки додаток почне відповідати.", max_lines=25, ms_per_output=4000)
wait("http://localhost:5050/misc/ping", 60)
r.term(T, P, [("./run.sh status", x("./run.sh status"))],
       "Команда status показує стан контейнерів, їхні IP-адреси в мережі notes-net, і перевіряє, що контейнер "
       "web бачить базу даних db на порту п'ять тисяч чотириста тридцять два.", max_lines=30)
r.web("Додаток з docker compose доступний на порту вісім тисяч вісімдесят. Видно нотатку, яку я раніше додав з "
      "додатку на хості, бо база даних та сама. Додаю ще одну.",
      lambda p: add_notes(p, "http://localhost:8080/", ["Нотатка через docker compose"]))


def pgadmin(p):
    from pga_flow import pgadmin_flow
    pgadmin_flow(p, OUT / "LR2" / "08_pgadmin.png")
    p.wait_for_timeout(1500)


try:
    r.web("Відкриваю pgAdmin на порту п'ять тисяч п'ятдесят. Сервер notes-db вже додано автоматично. Підключаюсь до нього, вводжу "
          "пароль бази, розгортаю дерево до таблиці notes і відкриваю її дані — тут ті самі нотатки, які я додавав через сайт.",
          pgadmin)
except Exception as exc:
    print("pgAdmin не вдалося записати:", str(exc).split("\n")[0])

r.term(T, P, [("./run.sh down", x("./run.sh down"))],
       "Наприкінці зупиняю всі контейнери командою run точка sh down. Дані бази залишаються в томі і будуть "
       "доступні при наступному запуску.")

r.card("Висновки", "", ["Dockerfile + запуск додатку в контейнері",
                        "Додаток на хості ↔ БД у контейнері",
                        "docker compose: web + PostgreSQL + pgAdmin в одній мережі",
                        "github.com/luengo336/unix-admin-labs"],
       "Отже, я контейнеризував свій клієнт-серверний додаток, налагодив його взаємодію з базою даних у контейнері "
       "та розгорнув мультиконтейнерне середовище з трьох контейнерів за допомогою docker compose і bash-скрипта. "
       "Дякую за увагу.")
r.finish("Озвучка — ЛР2")
