#!/bin/sh
set -eu

# Validate required runtime configuration before starting workers (never prints secrets)
python -m mapu_api.core.preflight

WORKERS="${MAPU_API_WORKERS:-2}"
FORWARDED_IPS="${MAPU_FORWARDED_ALLOW_IPS:-127.0.0.1,172.16.0.0/12,10.0.0.0/8,192.168.0.0/16}"

exec uvicorn mapu_api.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers "${WORKERS}" \
    --proxy-headers \
    --forwarded-allow-ips "${FORWARDED_IPS}" \
    --timeout-graceful-shutdown 15 \
    --no-access-log
