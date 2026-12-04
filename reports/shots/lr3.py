"""Скріншоти ЛР3: Kubernetes у Docker Desktop."""
import json, subprocess, time, urllib.request
from shot import sh, term, web, ROOT

D = ROOT / "LR3"
P = "student@pc:~/unix-admin-labs/LR3$"
T = "bash — ~/unix-admin-labs/LR3 (Docker Desktop + Kubernetes)"
x = lambda cmd: sh(cmd, cwd=D)

term("LR3/01_versions.png", T, [
    ("docker version --format 'Client {{.Client.Version}} / Server {{.Server.Version}}'",
     x("docker version --format 'Client {{.Client.Version}} / Server {{.Server.Version}}'")),
    ("kubectl version", x("kubectl version")),
    ("docker desktop kubernetes status", x("docker desktop kubernetes status")),
], prompt=P)
term("LR3/02_nodes.png", T, [("kubectl config current-context", x("kubectl config current-context")),
                             ("kubectl get nodes -o wide", x("kubectl get nodes -o wide"))], prompt=P)

x("./deploy-k8s.sh down")
time.sleep(5)
up = x("./deploy-k8s.sh up 2>&1 | grep -v '^#' ")
lines = up.split("\n")
cut = next(i for i, l in enumerate(lines) if "Усі поди" in l)
term("LR3/03_up.png", T, [("./deploy-k8s.sh up", "\n".join(lines[:cut]))], prompt=P, max_lines=30)

# доступ до додатку через port-forward
pf = subprocess.Popen(["kubectl", "-n", "notes", "port-forward", "svc/web", "8088:80"],
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(30):
    try:
        urllib.request.urlopen("http://localhost:8088/health", timeout=2); break
    except Exception:
        time.sleep(1)
for t in ("Нотатка з Kubernetes", "Под web → Service db → под postgres"):
    req = urllib.request.Request("http://localhost:8088/api/notes", data=json.dumps({"text": t}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req).read()
web("LR3/04_ui.png", "http://localhost:8088/", width=1000, height=480)
pf.kill()

term("LR3/05_test.png", T, [("./deploy-k8s.sh test", x("./deploy-k8s.sh test"))], prompt=P)
time.sleep(20)  # дати metrics-server зібрати метрики
term("LR3/06_info.png", T, [("./deploy-k8s.sh info", x("./deploy-k8s.sh info"))], prompt=P, max_lines=70)
web("LR3/07_actions.png", "https://github.com/luengo336/unix-admin-labs/actions/runs/47229274307",
    width=1300, height=750)
print("LR3 done")
