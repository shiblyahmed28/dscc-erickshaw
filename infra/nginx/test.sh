#!/usr/bin/env bash
# `nginx -t` on the dev and the production configuration (W1.3). Used by `make nginx-test`.
set -euo pipefail
cd "$(dirname "$0")"
IMG=nginx:1.27-alpine

echo "== dev (two portals: citizen :80, officer :8090)"
docker run --rm -e CITIZEN_PORT=8080 -e OFFICER_PORT=8090 \
  -v "$PWD/nginx.conf:/etc/nginx/nginx.conf:ro" \
  -v "$PWD/dev.conf.template:/etc/nginx/templates/default.conf.template:ro" \
  -v "$PWD/dev_common.conf:/etc/nginx/dev_common.conf:ro" \
  -v "$PWD/proxy_params.conf:/etc/nginx/proxy_params.conf:ro" \
  -v "$PWD/proxy_params_ws.conf:/etc/nginx/proxy_params_ws.conf:ro" \
  "$IMG" nginx -t 2>&1 | tail -2

echo "== prod (citizen/all :80/:443, officer :8090/:8453)"
docker run --rm -e NGINX_ENVSUBST_FILTER='^WEB_' -e WEB_S3_BUCKET=dscc-er -e WEB_HTTPS_PORT=443 \
  -e WEB_OFFICER_HTTPS_PORT=8453 -e WEB_CITIZEN_URL=https://citizen.example \
  -v "$PWD/nginx.prod.conf.template:/etc/nginx/templates/default.conf.template:ro" \
  -v "$PWD/nginx.prod.common.inc.template:/etc/nginx/templates/common.inc.template:ro" \
  -v "$PWD/proxy_params.conf:/etc/nginx/proxy_params.conf:ro" \
  --entrypoint sh "$IMG" -c '
    apk add -q openssl >/dev/null 2>&1; mkdir -p /etc/nginx/certs
    openssl req -x509 -newkey rsa:2048 -nodes -keyout /etc/nginx/certs/tls.key \
      -out /etc/nginx/certs/tls.crt -subj /CN=x -days 1 2>/dev/null
    /docker-entrypoint.d/20-envsubst-on-templates.sh >/dev/null
    nginx -t' 2>&1 | tail -2
