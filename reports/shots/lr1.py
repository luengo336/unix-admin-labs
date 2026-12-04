"""Скріншоти ЛР1: усе виконується у контейнері Ubuntu 24.04 від користувача student (через sudo)."""
import subprocess, tarfile, io, time
from shot import sh, term, web, ROOT

C = "lr1-shot"
subprocess.run(["docker", "rm", "-f", C], capture_output=True)
subprocess.run(["docker", "run", "-d", "--name", C, "--hostname", "ubuntu", "-p", "8081:80",
                "ubuntu:24.04", "sleep", "infinity"], check=True, capture_output=True)

# копіюємо проект у /home/student/unix-admin-labs
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as t:
    for d in ("app", "LR1"):
        t.add(ROOT / d, arcname=d)
subprocess.run(["docker", "exec", "-i", C, "bash", "-c",
                "apt-get update -qq && apt-get install -y -qq sudo curl >/dev/null && "
                "useradd -m -s /bin/bash student && echo 'student ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/student && "
                "mkdir -p /home/student/unix-admin-labs && tar -xf - -C /home/student/unix-admin-labs && "
                "chmod -R u+rwX,go+rX /home/student/unix-admin-labs && chmod +x /home/student/unix-admin-labs/LR1/*.sh && chown -R student /home/student"],
               input=buf.getvalue(), check=True, capture_output=True)

RUN = ["docker", "exec", "-u", "student", "-w", "/home/student/unix-admin-labs/LR1", C, "bash", "-c"]
P = "student@ubuntu:~/unix-admin-labs/LR1$"
T = "student@ubuntu: ~/unix-admin-labs/LR1 — bash (Ubuntu 24.04)"
x = lambda cmd: sh(cmd, runner=RUN)

# --- розділ 2: розгортання ---
deploy_out = x("sudo ./deploy.sh all 2>&1")
term("LR1/04_deploy.png", T, [("sudo ./deploy.sh all", deploy_out)], prompt=P, max_lines=16)

for t in ("Купити молоко", "Здати лабораторну №1", "Налаштувати Nginx"):
    x(f"curl -s -X POST -H 'Content-Type: application/json' -d '{{\"text\":\"{t}\"}}' localhost/api/notes")
term("LR1/05_status.png", T, [("sudo ./deploy.sh status", x("sudo ./deploy.sh status")),
                              ("curl -s localhost/api/notes", x("curl -s localhost/api/notes"))], prompt=P)
web("LR1/06_ui.png", "http://localhost:8081/", width=1000, height=560)

# --- розділ 1: варіант 4 ---
res = x("./long_names.sh /opt/notes-app/venv/lib 30 result.txt")
term("LR1/01_long_names.png", T, [("./long_names.sh /opt/notes-app/venv/lib 30 result.txt", res)], prompt=P, max_lines=30)
term("LR1/02_errors.png", T, [
    ("./long_names.sh", x("./long_names.sh; echo \"код виходу: $?\"")),
    ("./long_names.sh /nope 5", x("./long_names.sh /nope 5; echo \"код виходу: $?\"")),
    ("./long_names.sh /etc abc", x("./long_names.sh /etc abc; echo \"код виходу: $?\"")),
    ("./long_names.sh /etc 0", x("./long_names.sh /etc 0; echo \"код виходу: $?\"")),
], prompt=P)
term("LR1/03_result_file.png", T, [("ls -l result.txt", x("ls -l result.txt")),
                                   ("head -n 12 result.txt", x("head -n 12 result.txt"))], prompt=P)

# --- згортання ---
term("LR1/07_undeploy.png", T, [("sudo ./deploy.sh undeploy", x("sudo ./deploy.sh undeploy")),
                                ("ls /opt/notes-app", x("ls /opt/notes-app"))], prompt=P)

subprocess.run(["docker", "rm", "-f", C], capture_output=True)
print("LR1 done")
