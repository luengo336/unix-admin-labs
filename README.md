# Адміністрування Unix-подібних ОС — ЛР1, ЛР2, ЛР3

Спільний тестовий проект для всіх робіт — веб-додаток **Notes App** (`app/`, Python Flask).

| Папка | Що всередині | Як запустити |
|---|---|---|
| `app/` | код додатку, `Dockerfile`, `requirements.txt` | — |
| `LR1/` | `long_names.sh` (варіант №4), `deploy.sh` (Nginx + Gunicorn + systemd) | `./long_names.sh /usr/share 25 res.txt`; `sudo ./deploy.sh all` (Ubuntu) |
| `LR2/` | `docker-compose.yml` (web + PostgreSQL + pgAdmin), `run.sh` | `./run.sh single` · `./run.sh host` · `./run.sh up` · `./run.sh status` · `./run.sh down` |
| `LR3/` | маніфести Kubernetes `k8s/`, `deploy-k8s.sh` | `minikube start` → `./deploy-k8s.sh up` · `info` · `test` · `open` · `down` |
| `.github/workflows/` | CI/CD для ЛР3 (GitHub Actions + kind) | запускається автоматично при push у `main` |
| `reports/` | чернетки звітів (`.md` і `.docx`) | `python reports/build.py`, потім `python reports/to_docx.py` |

Адреси: ЛР2 — додаток http://localhost:8080, pgAdmin http://localhost:5050 (admin@example.com / admin);
ЛР3 — http://localhost:8088 після `./deploy-k8s.sh open`.
