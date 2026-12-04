"""Скріншоти ЛР2 (Docker / Docker Compose), команди виконуються в bash на ПК з Docker Desktop."""
import json, subprocess, time, urllib.request
from shot import sh, term, web, ROOT, BASH

D = ROOT / "LR2"
P = "student@pc:~/unix-admin-labs/LR2$"
T = "bash — ~/unix-admin-labs/LR2 (Docker Desktop)"
x = lambda cmd: sh(cmd, cwd=D)


def post(url, text):
    req = urllib.request.Request(url, data=json.dumps({"text": text}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req).read()


def wait(url, n=60):
    for _ in range(n):
        try:
            urllib.request.urlopen(url, timeout=2); return
        except Exception:
            time.sleep(2)
    raise RuntimeError(url)


x("./run.sh clean")

# --- початковий рівень ---
build = x("docker build -t notes-app:1.0 ../app 2>&1")
term("LR2/01_build.png", T, [("docker build -t notes-app:1.0 ../app", build)], prompt=P, max_lines=22)
single = x("./run.sh single 2>&1 | tail -4")
term("LR2/02_images_ps.png", T, [
    ("./run.sh single", single),
    ("docker images notes-app", x("docker images notes-app")),
    ("docker ps --filter name=notes-single", x("docker ps --filter name=notes-single --format 'table {{.ID}}\\t{{.Image}}\\t{{.Status}}\\t{{.Ports}}\\t{{.Names}}'")),
], prompt=P)
for t in ("Перша нотатка в контейнері", "Docker працює"):
    post("http://localhost:8090/api/notes", t)
web("LR2/03_single_ui.png", "http://localhost:8090/", width=1000, height=480)
x("docker rm -f notes-single")

# --- середній рівень: додаток на хості + БД у контейнері ---
log = open(ROOT / "reports" / "shots" / "host.log", "wb")
proc = subprocess.Popen([BASH, "-lc", "./run.sh host"], cwd=D, stdout=log, stderr=subprocess.STDOUT)
wait("http://localhost:5000/health", 120)
for t in ("Нотатка з додатку на хості", "БД працює в контейнері notes-db"):
    post("http://localhost:5000/api/notes", t)
time.sleep(1)
host_log = (ROOT / "reports" / "shots" / "host.log").read_text("utf-8", "replace")
term("LR2/04_host.png", T, [("./run.sh host", host_log.strip()),
                            ], prompt=P, max_lines=20)
web("LR2/04b_host_ui.png", "http://localhost:5000/", width=1000, height=480)
subprocess.run(["powershell", "-NoProfile", "-Command",
                "Get-NetTCPConnection -LocalPort 5000 -State Listen -EA SilentlyContinue | "
                "% { Stop-Process -Id $_.OwningProcess -Force }"], capture_output=True)
proc.kill()

# --- високий рівень: docker compose ---
up = x("./run.sh up 2>&1 | grep -v '^#' | tail -14")
term("LR2/05_up.png", T, [("./run.sh up", up)], prompt=P)
post("http://localhost:8080/api/notes", "Нотатка через docker compose")
term("LR2/06_status.png", T, [("./run.sh status", x("./run.sh status"))], prompt=P)
web("LR2/07_compose_ui.png", "http://localhost:8080/", width=1000, height=560)


def pgadmin(pg):
    pg.wait_for_timeout(4000)
    pg.get_by_text("Servers", exact=True).first.click()
    pg.keyboard.press("ArrowRight")
    pg.wait_for_timeout(1500)
    pg.get_by_text("notes-db", exact=True).first.click()
    pg.keyboard.press("ArrowRight")
    pg.wait_for_timeout(1500)
    pw = pg.locator("input[type=password]")
    if pw.count():
        pw.first.fill("notes")
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(3000)
    # Query Tool з запитом до таблиці notes
    pg.get_by_text("notes-db", exact=True).first.click()
    pg.keyboard.press("Alt+Shift+Q")
    pg.wait_for_timeout(4000)
    pg.keyboard.type("SELECT * FROM notes ORDER BY id;")
    pg.keyboard.press("F5")
    pg.wait_for_timeout(3000)


web("LR2/08_pgadmin.png", "http://localhost:5050/", width=1400, height=800, before=pgadmin)
print("LR2 done")
