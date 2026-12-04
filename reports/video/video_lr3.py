"""Відео ЛР3: Kubernetes у Docker Desktop."""
import subprocess, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "shots"))
from shot import sh, ROOT  # noqa: E402
from recorder import Recorder, STUDENT, GROUP  # noqa: E402

D = ROOT / "LR3"
P = "student@pc:~/unix-admin-labs/LR3$"
T = "bash — ~/unix-admin-labs/LR3 (Docker Desktop + Kubernetes)"
x = lambda cmd: sh(cmd, cwd=D)

x("./deploy-k8s.sh down"); time.sleep(10)
r = Recorder("ЛР3_відео", HERE / "out")

r.card("Лабораторна робота №3", "Використання оркестраторів для автоматизації процесів підготовки проекту до релізу",
       [STUDENT, f"група {GROUP}"],
       f"Мене звати Олексій Лук'янчук, група {GROUP}. Лабораторна робота номер три: оркестрація контейнерів у "
       "Kubernetes. Виконано всі рівні, включно зі скриптом розгортання та CI/CD.")

r.term(T, P, [("kubectl config current-context", x("kubectl config current-context")),
              ("kubectl get nodes", x("kubectl get nodes"))],
       "Як контейнеризатор я використовую Docker Desktop, а як оркестратор — вбудований у нього Kubernetes. "
       "Кластер складається з одного вузла, і він у стані Ready.")

r.term(T, P, [("ls k8s", x("ls k8s")), ("cat k8s/02-web.yaml", x("cat k8s/02-web.yaml"))],
       "Усі об'єкти описані в маніфестах у папці k8s. Ось веб-додаток: Deployment з двома копіями. У кожному поді "
       "два контейнери: сам додаток web і помічник log-reader. Вони обмінюються файлом журналу через спільний том "
       "типу emptyDir. Підключення до бази даних іде через Service з іменем db, а паролі беруться із Secret.",
       max_lines=90, ms_per_output=11000)

r.term(T, P, [("cat k8s/03-hostpath.yaml", x("cat k8s/03-hostpath.yaml"))],
       "А тут два окремі поди: log-writer кожні п'ять секунд записує повідомлення у файл, а log-reader читає цей "
       "файл. Вони працюють у різних подах, а дані передаються через том типу hostPath — папку на самому вузлі.",
       max_lines=60, ms_per_output=8000)

up = x("./deploy-k8s.sh up 2>&1 | grep -v '^#' | grep -v '^\\s*$'")
lines = up.split("\n"); cut = next(i for i, l in enumerate(lines) if "Усі поди" in l)
r.term(T, P, [("./deploy-k8s.sh up", "\n".join(lines[:cut]))],
       "Розгортаю все одним скриптом deploy-k8s точка sh up. Він збирає Docker-образ додатку, завантажує його в "
       "кластер, застосовує всі маніфести і чекає, поки всі поди будуть готові.", max_lines=35, ms_per_output=6000)

r.term(T, P, [("./deploy-k8s.sh info", x("./deploy-k8s.sh info"))],
       "Команда info виводить інформацію про розміщені сервіси: усі поди в кластері, запущені поди нашого простору "
       "імен з IP-адресами, які контейнери працюють у кожному поді, сервіси db і web, а також ресурси, виділені "
       "кожному поду.", max_lines=70, ms_per_output=8000)

r.term(T, P, [("./deploy-k8s.sh test", x("./deploy-k8s.sh test"))],
       "Перевіряю взаємодію. Тест перший: веб-под додає нотатку в базу даних, яка працює в іншому поді, через Service "
       "db. Тест другий: помічник у тому ж поді бачить журнал додатку через emptyDir. Тест третій: под log-reader "
       "читає повідомлення, які пише інший под log-writer, через hostPath.", max_lines=30, ms_per_output=4000)

pf = subprocess.Popen(["kubectl", "-n", "notes", "port-forward", "svc/web", "8088:80"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(30):
    try:
        urllib.request.urlopen("http://localhost:8088/health", timeout=2); break
    except Exception:
        time.sleep(1)


def ui(p):
    p.goto("http://localhost:8088/", wait_until="networkidle"); p.wait_for_timeout(1200)
    p.click("input[name=text]"); p.keyboard.type("Нотатка з кластера Kubernetes", delay=55)
    p.click("button[type=submit]"); p.wait_for_load_state("networkidle"); p.wait_for_timeout(1500)
    for _ in range(3):
        p.reload(wait_until="networkidle"); p.wait_for_timeout(1300)


r.web("Відкриваю сайт із кластера через port-forward на порту вісім тисяч вісімдесят вісім. Додаю нотатку. "
      "Якщо оновлювати сторінку, у верхньому рядку змінюється ім'я сервера: запити розподіляються між двома подами web, "
      "а дані в них спільні, бо зберігаються в базі.", ui)
pf.kill()

r.web("Найвищий рівень — CI/CD. При кожному завантаженні коду на GitHub у гілку main GitHub Actions створює "
      "тимчасовий кластер Kubernetes, запускає мій скрипт розгортання і тести. Усі запуски пройшли успішно.",
      lambda p: (p.goto("https://github.com/luengo336/unix-admin-labs/actions", wait_until="load"),
                 p.wait_for_timeout(5000)))

r.term(T, P, [("./deploy-k8s.sh down", x("./deploy-k8s.sh down"))],
       "Наприкінці видаляю всі об'єкти лабораторної однією командою: видаляється простір імен notes разом з усім вмістом.")

r.card("Висновки", "", ["Поди, Deployment, Service, Secret у Kubernetes",
                        "Обмін даними: emptyDir (у поді) і hostPath (між подами)",
                        "Скрипт deploy-k8s.sh + CI/CD у GitHub Actions",
                        "github.com/luengo336/unix-admin-labs"],
       "Отже, я розгорнув клієнт-серверний додаток і базу даних у Kubernetes у різних подах, налаштував обмін даними "
       "через томи emptyDir і hostPath, автоматизував розгортання скриптом і налаштував CI/CD. Дякую за увагу.")
r.finish("Озвучка — ЛР3")
