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
    elif docker inspect desktop-control-plane >/dev/null 2>&1; then
        log "   Kubernetes у Docker Desktop: імпортую образ у вузол desktop-control-plane"
        docker save "$IMAGE" | docker exec -i desktop-control-plane ctr -n k8s.io images import -
    else
        log "   minikube/kind не знайдено — вважаю, що кластер бачить локальні образи Docker"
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
    $K top pods --containers 2>/dev/null || echo "   metrics-server не встановлено (для minikube: minikube addons enable metrics-server)"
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
