# Лабораторна робота №3

**Дисципліна:** Адміністрування Unix-подібних операційних систем
**Тема:** Використання оркестраторів для автоматизації процесів підготовки проекту до релізу
**Виконав(ла):** ПІБ, група ____
**Мета:** навчитися встановлювати та налаштовувати оркестратори, готувати проект до релізу за допомогою систем оркестрації.

Виконано рівні: середній (1–5), високий (6–7), найвищий (8–9).

---

## 1. Функції розгорнутих додатків

| Об'єкт | Образ | Призначення |
|---|---|---|
| Deployment `web` (2 поди) | `notes-app:1.0` | веб-додаток «Нотатки» (Flask), HTML-інтерфейс і REST API |
| — контейнер `log-reader` у кожному поді `web` | `busybox` | sidecar: читає журнал запитів додатку зі спільного `emptyDir` |
| Deployment `postgres` | `postgres:16-alpine` | сервер БД для веб-додатку |
| Pod `log-writer` | `busybox` | кожні 5 с записує повідомлення у `hostPath`-том ноди |
| Pod `log-reader` | `busybox` | читає з того ж `hostPath`-тому (інший под) |
| Service `db` (ClusterIP) | — | DNS-ім'я `db` для доступу до БД з інших подів |
| Service `web` (NodePort 30080) | — | доступ до веб-додатку ззовні кластера, балансування між 2 подами |

Схема:
```
              кластер Kubernetes, namespace "notes"
 ┌────────── Pod web (x2) ──────────┐
 │ [web] ──пише──> emptyDir /logs   │      Service db      ┌─ Pod postgres ─┐
 │ [log-reader] <──читає──┘         │ ──── db:5432 ──────> │ [postgres]     │
 └──────────────────────────────────┘                      └────────────────┘
        ^ Service web (NodePort 30080)
 Pod log-writer ──> hostPath /tmp/notes-shared (нода) ──> Pod log-reader
```

## 2. Встановлення ПЗ

```bash
# Docker
sudo apt-get update && sudo apt-get install -y docker.io
sudo systemctl enable --now docker
sudo usermod -aG docker $USER      # доступ до Docker для поточного користувача (не тільки root)
# kubectl
curl -LO "https://dl.k8s.io/release/$(curl -Ls https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install kubectl /usr/local/bin/kubectl
# minikube
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube
minikube start --driver=docker
minikube addons enable metrics-server
```

> **[Скріншот 1]** — `docker version`, `kubectl version`, `minikube version`
> **[Скріншот 2]** — `minikube start`, `kubectl get nodes`

## 3. Послідовність конфігурування та запуску

1. Сервіси попередньо запущено локально через Docker Compose (ЛР2: `../LR2/run.sh up`).
2. Збірка образу: `docker build -t notes-app:1.0 ../app`.
3. Імпорт образу в кластер: `minikube image load notes-app:1.0`.
4. Застосування маніфестів: `kubectl apply -f k8s/` (namespace → БД → веб → hostPath-поди).
5. Очікування готовності: `kubectl rollout status`, `kubectl wait`.
6. Доступ до додатку: `kubectl -n notes port-forward svc/web 8088:80` → `http://localhost:8088`
   (або `minikube service web -n notes`).

Усе це виконує один скрипт: `./deploy-k8s.sh up`.

> **[Скріншот 3]** — виконання `./deploy-k8s.sh up`
> **[Скріншот 4]** — додаток у браузері через port-forward

## 4. Налаштування взаємодії сервісів

- **Под → под через Service (96+):** веб-поди підключаються до БД за DNS-іменем `db` (Service `db`, ClusterIP). Параметри підключення передаються зі Secret `db-secret`.
- **emptyDir (середній рівень):** у поді `web` два контейнери монтують один том `shared-logs`; `web` пише `/logs/app.log`, `log-reader` читає його і виводить у свій журнал.
- **hostPath (високий рівень):** поди `log-writer` і `log-reader` монтують директорію ноди `/tmp/notes-shared`; дані, записані одним подом, читаються іншим.

Результат `./deploy-k8s.sh test`:
```
Тест 1: веб-под web-78964fc999-64s5j -> Service db (інший под)
{"status":"created"}
[{"created_at":"2026-12-03 23:33:59","id":1,"text":"note from k8s"}]
Тест 2: emptyDir — sidecar log-reader бачить журнал контейнера web:
[sidecar] 2026-12-03T23:33:59 web-78964fc999-64s5j POST /api/notes 'note from k8s'
[sidecar] 2026-12-03T23:34:16 web-78964fc999-64s5j GET /api/notes
Тест 3: hostPath — под log-reader читає те, що пише под log-writer:
reader[log-reader] got: 2026-12-03 23:33:53 writer[log-writer] message #1
reader[log-reader] got: 2026-12-03 23:33:58 writer[log-writer] message #2
```

> **[Скріншот 5]** — `./deploy-k8s.sh test`

## 5. Інформація щодо запущених сервісів (`./deploy-k8s.sh info`)

```
Запущені поди (notes):
NAME                        READY   STATUS    IP          NODE
log-reader                  1/1     Running   10.42.0.7   node
log-writer                  1/1     Running   10.42.0.2   node
postgres-64c7968489-ftvkv   1/1     Running   10.42.0.5   node
web-59bdd4b5fc-8pf5w        2/2     Running   10.42.0.6   node
web-59bdd4b5fc-gddb8        2/2     Running   10.42.0.4   node

Запущені контейнери в кожному поді:
postgres-64c7968489-ftvkv:  postgres(ready=true)
web-59bdd4b5fc-8pf5w:       log-reader(ready=true) web(ready=true)
...
Сервіси:
db     ClusterIP   10.43.45.72     5432/TCP
web    NodePort    10.43.101.187   80:30080/TCP

Фактичне споживання (kubectl top):
POD                    NAME         CPU(cores)   MEMORY(bytes)
web-59bdd4b5fc-8pf5w   web          1m           52Mi
web-59bdd4b5fc-8pf5w   log-reader   1m           0Mi
...
```
Використані команди: `kubectl get pods -A` (усі поди), `kubectl get pods --field-selector=status.phase=Running` (запущені поди),
`kubectl get pods -o jsonpath=...containerStatuses` (запущені контейнери), `kubectl top pods --containers` (ресурси).

> **[Скріншот 6]** — `./deploy-k8s.sh info`

## 6. Лістинг конфігурацій

### `k8s/00-namespace.yaml`
```yaml
{{file:LR3/k8s/00-namespace.yaml}}
```

### `k8s/01-postgres.yaml`
```yaml
{{file:LR3/k8s/01-postgres.yaml}}
```

### `k8s/02-web.yaml`
```yaml
{{file:LR3/k8s/02-web.yaml}}
```

### `k8s/03-hostpath.yaml`
```yaml
{{file:LR3/k8s/03-hostpath.yaml}}
```

## 7. Скрипт запуску всіх налаштувань `deploy-k8s.sh` (96+)

```bash
{{file:LR3/deploy-k8s.sh}}
```

## 8. CI/CD (100 балів) — `.github/workflows/k8s-deploy.yml`

При кожному `push` у гілку `main` GitHub Actions створює тимчасовий кластер Kubernetes (kind),
запускає `deploy-k8s.sh up` (збірка образу, завантаження в кластер, застосування маніфестів) та
`deploy-k8s.sh test`; при помилці виводить діагностику.

```yaml
{{file:.github/workflows/k8s-deploy.yml}}
```

Успішний запуск: https://github.com/luengo336/unix-admin-labs/actions/runs/47229274307

> **[Скріншот 7]** — вкладка Actions на GitHub з успішним запуском

## Висновки

Встановлено Docker, kubectl та minikube. Веб-додаток і БД розгорнуто в кластері Kubernetes у різних
подах; налаштовано обмін даними між контейнерами одного поду (emptyDir), між подами на ноді
(hostPath) та взаємодію сервісів через Service. Розгортання автоматизовано скриптом і CI/CD-конвеєром
GitHub Actions. Посилання на GitHub: https://github.com/luengo336/unix-admin-labs.
