#!/bin/sh
set -eu

: "${RABBITMQ_VHOST:?RABBITMQ_VHOST is required}"
: "${RABBITMQ_APP_USER:?RABBITMQ_APP_USER is required}"
: "${RABBITMQ_APP_PASSWORD:?RABBITMQ_APP_PASSWORD is required}"

rabbitmqctl add_vhost "${RABBITMQ_VHOST}" 2>/dev/null || true
rabbitmqctl add_user "${RABBITMQ_APP_USER}" "${RABBITMQ_APP_PASSWORD}" 2>/dev/null || true
rabbitmqctl change_password "${RABBITMQ_APP_USER}" "${RABBITMQ_APP_PASSWORD}"
rabbitmqctl clear_tags "${RABBITMQ_APP_USER}" 2>/dev/null || true
rabbitmqctl set_permissions \
    -p "${RABBITMQ_VHOST}" \
    "${RABBITMQ_APP_USER}" \
    '^(specductor\..*)$' \
    '^(specductor\..*)$' \
    '^(specductor\..*)$'
