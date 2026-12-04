"""Відео ЛР1. Усе виконується в контейнері Ubuntu 24.04 від користувача student."""
import io, subprocess, sys, tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shots"))
from shot import sh, ROOT  # noqa: E402
from recorder import Recorder, STUDENT, GROUP  # noqa: E402

C = "lr1-video"
subprocess.run(["docker", "rm", "-f", C], capture_output=True)
subprocess.run(["docker", "run", "-d", "--name", C, "--hostname", "ubuntu", "-p", "8081:80",
                "ubuntu:24.04", "sleep", "infinity"], check=True, capture_output=True)
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as t:
    for d in ("app", "LR1"):
        t.add(ROOT / d, arcname=d)
subprocess.run(["docker", "exec", "-i", C, "bash", "-c",
                "apt-get update -qq && apt-get install -y -qq sudo curl >/dev/null && "
                "useradd -m -s /bin/bash student && echo 'student ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/student && "
                "mkdir -p /home/student/unix-admin-labs && tar -xf - -C /home/student/unix-admin-labs && "
                "chmod -R u+rwX,go+rX /home/student/unix-admin-labs && chmod +x /home/student/unix-admin-labs/LR1/*.sh && "
                "chown -R student /home/student"], input=buf.getvalue(), check=True, capture_output=True)
RUN = ["docker", "exec", "-u", "student", "-w", "/home/student/unix-admin-labs/LR1", C, "bash", "-c"]
x = lambda cmd: sh(cmd, runner=RUN)
P = "student@ubuntu:~/unix-admin-labs/LR1$"
T = "student@ubuntu: ~/unix-admin-labs/LR1 — bash (Ubuntu 24.04)"

r = Recorder("ЛР1_відео", HERE / "out")

r.card("Лабораторна робота №1", "Використання середовища Linux для організації розміщення веб-проекту",
       [STUDENT, f"група {GROUP}"],
       f"Добрий день. Мене звати Олексій Лук'янчук, група {GROUP}. Це лабораторна робота номер один: "
       "використання середовища Linux для розміщення веб-проекту.")

r.web("Увесь код проекту та скрипти розміщено на GitHub у репозиторії unix-admin-labs. "
      "Для першої лабораторної потрібні дві папки: LR1 зі скриптами та app з веб-додатком.",
      lambda p: (p.goto("https://github.com/luengo336/unix-admin-labs", wait_until="load"),
                 p.wait_for_timeout(1500), p.mouse.wheel(0, 350), p.wait_for_timeout(1500)))

r.term(T, P, [("cat /etc/os-release | head -2", x("cat /etc/os-release | head -2")),
              ("ls -l", x("ls -l"))],
       "Роботу виконую в Linux, дистрибутив Ubuntu 24.04. У папці LR1 два скрипти: "
       "long_names точка sh — це мій індивідуальний варіант, і deploy точка sh — розгортання веб-додатку.")

src = x("cat long_names.sh")
r.term(T, P, [("cat long_names.sh", src)],
       "Мій варіант — номер чотири: рекурсивний пошук файлів з довгими іменами. Скрипт приймає директорію і мінімальну "
       "довжину імені. Спочатку він перевіряє параметри. Потім команда find створює готовий список усіх файлів, "
       "цикл for перебирає цей список і відбирає імена, довші за задане число. Далі sort сортує результат за повним "
       "шляхом, а tee виводить його одночасно на екран і у файл.", max_lines=80, ms_per_output=9000)

r.term(T, P, [("./long_names.sh", x("./long_names.sh")),
              ("./long_names.sh /nope 5", x("./long_names.sh /nope 5")),
              ("./long_names.sh /etc abc", x("./long_names.sh /etc abc"))],
       "Перевіряю обробку помилок. Без параметрів скрипт показує, як ним користуватися. Якщо директорії не існує "
       "або друге значення не є натуральним числом, виводиться зрозуміле повідомлення про помилку.")

deploy = x("sudo ./deploy.sh all 2>&1")
r.term(T, P, [("sudo ./deploy.sh all", deploy)],
       "Тепер розгортаю веб-додаток. Скрипт deploy встановлює веб-сервер Nginx і Python, копіює додаток у папку opt, "
       "створює віртуальне середовище, systemd-сервіс і конфігурацію Nginx як reverse proxy: запити з порту "
       "вісімдесят передаються додатку на порт вісім тисяч. Наприкінці скрипт сам перевіряє, що сайт відповідає.",
       max_lines=40, ms_per_output=7000)

res = x("./long_names.sh /opt/notes-app/venv/lib 30 result.txt")
r.term(T, P, [("./long_names.sh /opt/notes-app/venv/lib 30 result.txt", res),
              ("head -n 8 result.txt", x("head -n 8 result.txt"))],
       "Запускаю свій скрипт з правильними параметрами: шукаю у встановленому додатку файли з іменем довшим за "
       "тридцять символів. Отримано відсортований список з повними шляхами, а команда head показує, що той самий "
       "результат записано у файл result точка txt.", max_lines=30, ms_per_output=4000)


def ui(p):
    p.goto("http://localhost:8081/", wait_until="networkidle")
    p.wait_for_timeout(1500)
    for t in ("Купити молоко", "Здати лабораторну роботу №1"):
        p.click("input[name=text]"); p.keyboard.type(t, delay=60); p.wait_for_timeout(400)
        p.click("button[type=submit]"); p.wait_for_load_state("networkidle"); p.wait_for_timeout(1200)
    p.locator("button.del").first.click(); p.wait_for_load_state("networkidle"); p.wait_for_timeout(1500)


r.web("Відкриваю сайт у браузері. Це мій клієнт-серверний додаток Notes App: клієнт — сторінка в браузері, "
      "сервер — додаток на Python. Додаю дві нотатки і видаляю одну — дані зберігаються на сервері.", ui)

r.term(T, P, [("sudo ./deploy.sh status", x("sudo ./deploy.sh status"))],
       "Команда status показує, що працюють процеси Nginx і сервер додатку Gunicorn, а перевірка стану "
       "відповідає статусом ok.", max_lines=30)

r.term(T, P, [("sudo ./deploy.sh undeploy", x("sudo ./deploy.sh undeploy")),
              ("ls /opt/notes-app", x("ls /opt/notes-app"))],
       "Команда undeploy згортає додаток: зупиняє його, видаляє конфігурацію та файли. Папки opt notes-app більше немає.")

r.card("Висновки", "", ["bash-скрипт варіанту №4: find + for + sort + tee",
                        "Автоматичне розгортання і згортання веб-додатку на Nginx",
                        "github.com/luengo336/unix-admin-labs"],
       "Отже, у роботі я написав bash-скрипт за своїм варіантом і автоматизував розгортання та згортання "
       "веб-додатку на сервері Nginx. Дякую за увагу.")

r.finish("Озвучка — ЛР1")
subprocess.run(["docker", "rm", "-f", C], capture_output=True)
