from shot import sh, term, ROOT
D = ROOT / "LR3"; P = "student@pc:~/unix-admin-labs/LR3$"; T = "bash — ~/unix-admin-labs/LR3 (Docker Desktop + Kubernetes)"
x = lambda c: sh(c, cwd=D)
x("./deploy-k8s.sh down"); import time; time.sleep(8)
up = x("./deploy-k8s.sh up 2>&1 | grep -v '^#' | grep -v '^\s*$'")
lines = up.split("\n"); cut = next(i for i, l in enumerate(lines) if "Усі поди" in l)
term("LR3/03_up.png", T, [("./deploy-k8s.sh up", "\n".join(lines[:cut]))], prompt=P, max_lines=32)
x("./deploy-k8s.sh test")
term("LR3/05_test.png", T, [("./deploy-k8s.sh test", x("./deploy-k8s.sh test"))], prompt=P)
term("LR3/06_info.png", T, [("./deploy-k8s.sh info", x("./deploy-k8s.sh info"))], prompt=P, max_lines=70, width=1300)
