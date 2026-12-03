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
# Окремий простір імен для всіх об'єктів лабораторної
apiVersion: v1
kind: Namespace
metadata:
  name: notes
```

### `k8s/01-postgres.yaml`
```yaml
# ---------------------------------------------------------------
# Сервіс БД: PostgreSQL в окремому поді + Service "db"
# Веб-додаток (інший под) звертається до нього за DNS-іменем db:5432
# ---------------------------------------------------------------
apiVersion: v1
kind: Secret
metadata:
  name: db-secret
  namespace: notes
type: Opaque
stringData:                 # навчальні значення; у реальному проекті — не зберігати в git
  POSTGRES_DB: notes
  POSTGRES_USER: notes
  POSTGRES_PASSWORD: notes
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
  namespace: notes
  labels: { app: postgres }
spec:
  replicas: 1
  selector:
    matchLabels: { app: postgres }
  template:
    metadata:
      labels: { app: postgres }
    spec:
      containers:
        - name: postgres
          image: postgres:16-alpine
          ports:
            - containerPort: 5432
          envFrom:
            - secretRef: { name: db-secret }
          readinessProbe:
            exec:
              command: ["pg_isready", "-U", "notes", "-d", "notes"]
            initialDelaySeconds: 5
            periodSeconds: 5
          resources:
            requests: { cpu: 50m, memory: 64Mi }
            limits:   { cpu: 500m, memory: 256Mi }
          volumeMounts:
            - name: pgdata
              mountPath: /var/lib/postgresql/data
      volumes:
        - name: pgdata
          emptyDir: {}      # для лабораторної достатньо; у продакшні — PersistentVolumeClaim
---
apiVersion: v1
kind: Service
metadata:
  name: db
  namespace: notes
spec:
  selector: { app: postgres }
  ports:
    - port: 5432
      targetPort: 5432
```

### `k8s/02-web.yaml`
```yaml
# ---------------------------------------------------------------
# Веб-додаток Notes App.
# Кожен под містить ДВА контейнери (середній рівень):
#   web        — сам додаток, пише журнал запитів у /logs/app.log
#   log-reader — "sidecar", читає цей журнал і виводить у свій stdout
# Обмін даними між ними — через volume типу emptyDir "shared-logs".
# Додаток підключається до БД в ІНШОМУ поді через Service "db" (96+).
# ---------------------------------------------------------------
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: notes
  labels: { app: web }
spec:
  replicas: 2
  selector:
    matchLabels: { app: web }
  template:
    metadata:
      labels: { app: web }
    spec:
      containers:
        - name: web
          image: notes-app:1.0
          imagePullPolicy: IfNotPresent      # образ зібрано локально і завантажено в кластер
          ports:
            - containerPort: 5000
          env:
            - { name: DB_HOST, value: db }
            - { name: DB_PORT, value: "5432" }
            - { name: LOG_FILE, value: /logs/app.log }
            - name: DB_NAME
              valueFrom: { secretKeyRef: { name: db-secret, key: POSTGRES_DB } }
            - name: DB_USER
              valueFrom: { secretKeyRef: { name: db-secret, key: POSTGRES_USER } }
            - name: DB_PASSWORD
              valueFrom: { secretKeyRef: { name: db-secret, key: POSTGRES_PASSWORD } }
          readinessProbe:
            httpGet: { path: /health, port: 5000 }
            initialDelaySeconds: 5
            periodSeconds: 5
          resources:
            requests: { cpu: 50m, memory: 64Mi }
            limits:   { cpu: 500m, memory: 256Mi }
          volumeMounts:
            - name: shared-logs
              mountPath: /logs
        - name: log-reader
          image: busybox:1.36
          command: ["sh", "-c", "tail -F /logs/app.log 2>/dev/null | while read -r l; do echo \"[sidecar] $l\"; done"]
          resources:
            requests: { cpu: 10m, memory: 16Mi }
            limits:   { cpu: 100m, memory: 32Mi }
          volumeMounts:
            - name: shared-logs
              mountPath: /logs
      securityContext:
        fsGroup: 1000          # щоб користувач appuser міг писати у volume
      volumes:
        - name: shared-logs
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: notes
spec:
  type: NodePort
  selector: { app: web }
  ports:
    - port: 80
      targetPort: 5000
      nodePort: 30080
```

### `k8s/03-hostpath.yaml`
```yaml
# ---------------------------------------------------------------
# Високий рівень: volume типу hostPath (на рівні ноди).
# Два РІЗНІ поди на одній ноді використовують одну директорію ноди
# /tmp/notes-shared:
#   log-writer — щоп'ять секунд дописує рядок у /data/shared.log
#   log-reader — читає цей файл з іншого поду і показує в журналі
# ---------------------------------------------------------------
apiVersion: v1
kind: Pod
metadata:
  name: log-writer
  namespace: notes
  labels: { app: log-writer }
spec:
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "i=0; while true; do i=$((i+1)); echo \"$(date '+%F %T') writer[$HOSTNAME] message #$i\" >> /data/shared.log; sleep 5; done"]
      resources:
        limits: { cpu: 50m, memory: 16Mi }
      volumeMounts:
        - name: node-dir
          mountPath: /data
  volumes:
    - name: node-dir
      hostPath:
        path: /tmp/notes-shared
        type: DirectoryOrCreate
---
apiVersion: v1
kind: Pod
metadata:
  name: log-reader
  namespace: notes
  labels: { app: log-reader }
spec:
  containers:
    - name: reader
      image: busybox:1.36
      command: ["sh", "-c", "tail -F /data/shared.log 2>/dev/null | while read -r l; do echo \"reader[$HOSTNAME] got: $l\"; done"]
      resources:
        limits: { cpu: 50m, memory: 16Mi }
      volumeMounts:
        - name: node-dir
          mountPath: /data
          readOnly: true
  volumes:
    - name: node-dir
      hostPath:
        path: /tmp/notes-shared
        type: DirectoryOrCreate
```

## 7. Скрипт запуску всіх налаштувань `deploy-k8s.sh` (96+)

```bash
#!/usr/bin/env bash
# =====================================================================
# ЛР3, найвищий рівень: скрипт запуску всіх налаштувань на оркестраторі.
#
#   ./deploy-k8s.sh up      — зібрати образ, завантажити в кластер, застосувати маніфести
#   ./deploy-k8s.sh info    — інформація: всі поди, запущені поди, контейнери, ресурси
#   ./deploy-k8s.sh test    — перевірка: веб-додаток <-> БД, emptyDir, hostPath
#   ./deploy-k8s.sh open    — прокинути порт: http://localhost:8088
#   ./deploy-k8s.sh down    — видалити всі об'єкти (namespace notes)
#
# Кластер: minikube (рекомендовано), kind або Kubernetes у Docker Desktop.
# Змінна SKIP_BUILD=1 — не збирати/не завантажувати образ (вже є в кластері).
# =====================================================================
set -euo pipefail
export MSYS_NO_PATHCONV=1

cd "$(dirname "${BASH_SOURCE[0]}")"
NS=notes
IMAGE=notes-app:1.0
K="kubectl -n $NS"

log() { echo -e "\e[35m[k8s]\e[0m $*"; }

build_and_load() {
    [ "${SKIP_BUILD:-0}" = "1" ] && { log "Пропускаю збірку образу (SKIP_BUILD=1)"; return; }
    log "1. Збірка Docker-образу $IMAGE"
    docker build -t "$IMAGE" ../app
    log "2. Завантаження образу в кластер"
    if command -v minikube >/dev/null && minikube status >/dev/null 2>&1; then
        minikube image load "$IMAGE"
    elif command -v kind >/dev/null && kind get clusters 2>/dev/null | grep -q .; then
        kind load docker-image "$IMAGE" --name "$(kind get clusters | head -1)"
    else
        log "   minikube/kind не знайдено — вважаю, що кластер бачить локальні образи Docker (Docker Desktop)"
    fi
}

up() {
    command -v kubectl >/dev/null || { echo "kubectl не встановлено"; exit 1; }
    kubectl cluster-info >/dev/null || { echo "Кластер недоступний. Запустіть: minikube start"; exit 1; }
    build_and_load
    log "3. Застосування маніфестів (namespace, БД, веб, hostPath-поди)"
    kubectl apply -f k8s/
    log "4. Очікування готовності"
    $K rollout status deployment/postgres --timeout=180s
    $K rollout status deployment/web --timeout=180s
    kubectl wait -n $NS --for=condition=Ready pod/log-writer pod/log-reader --timeout=120s
    info
}

info() {
    log "Усі поди в кластері:";            kubectl get pods -A
    echo; log "Запущені поди ($NS):";      $K get pods --field-selector=status.phase=Running -o wide
    echo; log "Запущені контейнери в кожному поді:"
    $K get pods -o jsonpath='{range .items[*]}{.metadata.name}{":\t"}{range .status.containerStatuses[*]}{.name}{"(ready="}{.ready}{") "}{end}{"\n"}{end}'
    echo; log "Сервіси:";                   $K get svc
    echo; log "Ресурси (requests/limits):"
    $K get pods -o custom-columns='POD:.metadata.name,CPU_REQ:.spec.containers[*].resources.requests.cpu,MEM_REQ:.spec.containers[*].resources.requests.memory,CPU_LIM:.spec.containers[*].resources.limits.cpu,MEM_LIM:.spec.containers[*].resources.limits.memory'
    echo; log "Фактичне споживання (kubectl top, потрібен metrics-server):"
    $K top pods --containers 2>/dev/null || echo "   metrics-server не встановлено (minikube addons enable metrics-server)"
}

test_all() {
    local pod; pod=$($K get pod -l app=web -o jsonpath='{.items[0].metadata.name}')
    log "Тест 1: веб-под $pod -> Service db (інший под)"
    $K exec "$pod" -c web -- python -c "import urllib.request,json;req=urllib.request.Request('http://localhost:5000/api/notes',data=json.dumps({'text':'note from k8s'}).encode(),headers={'Content-Type':'application/json'});print(urllib.request.urlopen(req).read().decode());print(urllib.request.urlopen('http://web.notes.svc/api/notes').read().decode())"
    log "Тест 2: emptyDir — sidecar log-reader бачить журнал контейнера web:"
    sleep 3; $K logs "$pod" -c log-reader --tail=3
    log "Тест 3: hostPath — под log-reader читає те, що пише под log-writer:"
    sleep 6; $K logs log-reader --tail=3
}

case "${1:-}" in
    up)   up ;;
    info) info ;;
    test) test_all ;;
    open) log "http://localhost:8088 (Ctrl+C — зупинити)"; $K port-forward svc/web 8088:80 ;;
    down) kubectl delete namespace $NS --ignore-not-found ;;
    *) sed -n '3,13p' "$0"; exit 1 ;;
esac
```

## 8. CI/CD (100 балів) — `.github/workflows/k8s-deploy.yml`

При кожному `push` у гілку `main` GitHub Actions створює тимчасовий кластер Kubernetes (kind),
запускає `deploy-k8s.sh up` (збірка образу, завантаження в кластер, застосування маніфестів) та
`deploy-k8s.sh test`; при помилці виводить діагностику.

```yaml
# ЛР3, п.9 (100 балів): CI/CD — при кожному push у main GitHub Actions
# піднімає тимчасовий Kubernetes-кластер (kind), запускає скрипт
# LR3/deploy-k8s.sh та перевіряє, що все працює.
name: k8s-deploy

on:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - name: Отримати код
        uses: actions/checkout@v4

      - name: Створити кластер Kubernetes (kind)
        uses: helm/kind-action@v1
        with:
          cluster_name: notes

      - name: Розгорнути додаток скриптом
        run: |
          chmod +x LR3/deploy-k8s.sh
          ./LR3/deploy-k8s.sh up

      - name: Перевірити роботу
        run: ./LR3/deploy-k8s.sh test

      - name: Діагностика при помилці
        if: failure()
        run: |
          kubectl get all -n notes
          kubectl describe pods -n notes | tail -80
```

Успішний запуск: https://github.com/luengo336/unix-admin-labs/actions/runs/47229274307

> **[Скріншот 7]** — вкладка Actions на GitHub з успішним запуском

## Висновки

Встановлено Docker, kubectl та minikube. Веб-додаток і БД розгорнуто в кластері Kubernetes у різних
подах; налаштовано обмін даними між контейнерами одного поду (emptyDir), між подами на ноді
(hostPath) та взаємодію сервісів через Service. Розгортання автоматизовано скриптом і CI/CD-конвеєром
GitHub Actions. Посилання на GitHub: https://github.com/luengo336/unix-admin-labs.
