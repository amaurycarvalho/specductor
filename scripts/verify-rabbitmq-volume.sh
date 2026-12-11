#!/usr/bin/env bash
set -euo pipefail

IMAGE="rabbitmq:4.4.1-management@sha256:73dca939cbad888a3111f3db20800f1d30d6c66cae55339423bbfa4e7a425fb7"
SUFFIX="$(date +%s)-$$"
VOLUME="specductor-rabbitmq-volume-test-${SUFFIX}"
CONTAINER="specductor-rabbitmq-volume-test-${SUFFIX}"
PASSWORD="volume-test-password-${SUFFIX}"

cleanup() {
    docker rm -f "${CONTAINER}" >/dev/null 2>&1 || true
    docker volume rm "${VOLUME}" >/dev/null 2>&1 || true
}

on_error() {
    echo "RabbitMQ disposable volume test failed." >&2
    docker logs --tail=100 "${CONTAINER}" >&2 || true
}

trap cleanup EXIT
trap on_error ERR

if ! docker info >/dev/null 2>&1; then
    echo "Docker daemon is unavailable; cannot run the disposable volume test." >&2
    exit 1
fi

wait_healthy() {
    local status
    for _ in $(seq 1 60); do
        status="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "${CONTAINER}")"
        if [ "${status}" = "healthy" ]; then
            return 0
        fi
        if [ "${status}" = "unhealthy" ]; then
            docker logs --tail=50 "${CONTAINER}" >&2 || true
            echo "RabbitMQ became unhealthy." >&2
            return 1
        fi
        sleep 1
    done
    docker logs --tail=50 "${CONTAINER}" >&2 || true
    echo "RabbitMQ did not become healthy before the timeout." >&2
    return 1
}

docker volume create "${VOLUME}" >/dev/null
docker run -d \
    --name "${CONTAINER}" \
    --hostname rabbitmq \
    -v "${VOLUME}:/var/lib/rabbitmq" \
    -e "RABBITMQ_DEFAULT_USER=volume-test-admin" \
    -e "RABBITMQ_DEFAULT_PASS=${PASSWORD}" \
    -e "RABBITMQ_DEFAULT_VHOST=specductor" \
    --health-cmd 'gosu rabbitmq rabbitmq-diagnostics -q ping' \
    --health-interval 5s \
    --health-timeout 5s \
    --health-retries 12 \
    --health-start-period 10s \
    "${IMAGE}" >/dev/null

wait_healthy

cookie_path="/var/lib/rabbitmq/.erlang.cookie"
cookie_owner="$(docker exec "${CONTAINER}" stat -c '%u:%g' "${cookie_path}")"
cookie_mode="$(docker exec "${CONTAINER}" stat -c '%a' "${cookie_path}")"
echo "cookie owner/mode: ${cookie_owner} ${cookie_mode}"
if [ "${cookie_owner}" != "999:999" ]; then
    echo "Expected cookie owner 999:999, got ${cookie_owner}" >&2
    exit 1
fi
if [ "${cookie_mode}" != "400" ]; then
    echo "Expected cookie mode 400, got ${cookie_mode}" >&2
    exit 1
fi

pid1_uid="$(docker exec "${CONTAINER}" stat -c '%u' /proc/1)"
echo "pid 1 uid: ${pid1_uid}"
if [ "${pid1_uid}" != "999" ]; then
    echo "Expected PID 1 to run as rabbitmq UID 999, got ${pid1_uid}" >&2
    exit 1
fi

docker exec --user rabbitmq "${CONTAINER}" sh -c \
    'printf persistent > /var/lib/rabbitmq/.volume-test-marker'
cookie_identity_before="$(docker exec "${CONTAINER}" stat -c '%i:%u:%g:%a' "${cookie_path}")"
echo "cookie identity before restart: ${cookie_identity_before}"

docker restart "${CONTAINER}" >/dev/null
wait_healthy

cookie_identity_after="$(docker exec "${CONTAINER}" stat -c '%i:%u:%g:%a' "${cookie_path}")"
echo "cookie identity after restart: ${cookie_identity_after}"
if [ "${cookie_identity_before}" != "${cookie_identity_after}" ]; then
    echo "Cookie identity changed across restart" >&2
    exit 1
fi
if ! docker exec "${CONTAINER}" test -f /var/lib/rabbitmq/.volume-test-marker; then
    echo "Persisted marker did not survive restart" >&2
    exit 1
fi

echo "RabbitMQ disposable volume test passed."
echo "  image: ${IMAGE}"
echo "  volume: ${VOLUME}"
echo "  cookie owner/mode: ${cookie_owner} ${cookie_mode}"
echo "  pid 1 uid: ${pid1_uid}"
echo "  restart preserved cookie identity and persisted marker"
