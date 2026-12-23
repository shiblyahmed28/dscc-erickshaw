#!/usr/bin/env bash
# `nginx -t` on the dev and the production configuration (W1.3). Used by `make nginx-test`.
set -euo pipefail
cd "$(dirname "$0")"
IMG=nginx:1.27-alpine

echo "== dev (two portals: citizen :80, officer :8090)"
docker run --rm -e CITIZEN_PORT=9080 -e OFFICER_PORT=9090 -e NIDMOCK_PUBLIC_URL=http://nidmock.example \
  -v "$PWD/nginx.conf:/etc/nginx/nginx.conf:ro" \
  -v "$PWD/dev.conf.template:/etc/nginx/templates/default.conf.template:ro" \
  -v "$PWD/dev_common.conf:/etc/nginx/dev_common.conf:ro" \
  -v "$PWD/proxy_params.conf:/etc/nginx/proxy_params.conf:ro" \
  -v "$PWD/proxy_params_ws.conf:/etc/nginx/proxy_params_ws.conf:ro" \
  -v "$PWD/homepage_headers.conf:/etc/nginx/homepage_headers.conf:ro" \
  -v "$PWD/security_headers.conf:/etc/nginx/security_headers.conf:ro" \
  "$IMG" nginx -t 2>&1 | tail -2

echo "== prod (citizen/all :80/:443, officer :8090/:8453)"
docker run --rm -e NGINX_ENVSUBST_FILTER='^WEB_' -e WEB_S3_BUCKET=dscc-er -e WEB_HTTPS_PORT=443 \
  -e WEB_OFFICER_HTTPS_PORT=8453 -e WEB_CITIZEN_URL=https://citizen.example \
  -v "$PWD/nginx.prod.conf.template:/etc/nginx/templates/default.conf.template:ro" \
  -v "$PWD/nginx.prod.common.inc.template:/etc/nginx/templates/common.inc.template:ro" \
  -v "$PWD/proxy_params.conf:/etc/nginx/proxy_params.conf:ro" \
  -v "$PWD/homepage_headers.conf:/etc/nginx/homepage_headers.conf:ro" \
  -v "$PWD/security_headers.conf:/etc/nginx/security_headers.conf:ro" \
  -v "$PWD/csp_spa.conf:/etc/nginx/csp_spa.conf:ro" \
  --entrypoint sh "$IMG" -c '
    apk add -q openssl >/dev/null 2>&1; mkdir -p /etc/nginx/certs
    openssl req -x509 -newkey rsa:2048 -nodes -keyout /etc/nginx/certs/tls.key \
      -out /etc/nginx/certs/tls.crt -subj /CN=x -days 1 2>/dev/null
    /docker-entrypoint.d/20-envsubst-on-templates.sh >/dev/null
    nginx -t' 2>&1 | tail -2

# X10.3 audit (block A5): /assets/ serves the homepage's files AND the apps' hashed bundles
echo "== prod /assets/ (homepage logo and the apps' bundles)"
docker run --rm -e NGINX_ENVSUBST_FILTER='^WEB_' -e WEB_S3_BUCKET=dscc-er -e WEB_HTTPS_PORT=443 \
  -e WEB_OFFICER_HTTPS_PORT=8453 -e WEB_CITIZEN_URL=https://citizen.example \
  -v "$PWD/nginx.prod.conf.template:/etc/nginx/templates/default.conf.template:ro" \
  -v "$PWD/nginx.prod.common.inc.template:/etc/nginx/templates/common.inc.template:ro" \
  -v "$PWD/proxy_params.conf:/etc/nginx/proxy_params.conf:ro" \
  -v "$PWD/homepage_headers.conf:/etc/nginx/homepage_headers.conf:ro" \
  -v "$PWD/security_headers.conf:/etc/nginx/security_headers.conf:ro" \
  -v "$PWD/csp_spa.conf:/etc/nginx/csp_spa.conf:ro" \
  --entrypoint sh "$IMG" -c '
    apk add -q openssl >/dev/null 2>&1; mkdir -p /etc/nginx/certs
    openssl req -x509 -newkey rsa:2048 -nodes -keyout /etc/nginx/certs/tls.key \
      -out /etc/nginx/certs/tls.crt -subj /CN=x -days 1 2>/dev/null
    /docker-entrypoint.d/20-envsubst-on-templates.sh >/dev/null
    mkdir -p /usr/share/nginx/homepage/assets /usr/share/nginx/html/assets
    echo logo > /usr/share/nginx/homepage/assets/logo.png
    echo app > /usr/share/nginx/html/assets/citizen-Abc123.js
    nginx
    code() { curl -sk -o /dev/null -w "%{http_code}" "https://127.0.0.1$1"; }
    [ "$(code /assets/logo.png)" = 200 ] || { echo "FAIL: homepage logo"; exit 1; }
    [ "$(code /assets/citizen-Abc123.js)" = 200 ] || { echo "FAIL: app bundle"; exit 1; }
    [ "$(code /assets/nothing.js)" = 404 ] || { echo "FAIL: unknown asset"; exit 1; }
    echo "prod /assets/: ok"'

# H1: the homepage's runtime configuration (10-homepage-config.sh renders config.template.js).
# With the variables set, the file carries them; with none set, the development defaults.
echo "== homepage config.js (envsubst)"
ROOT="$(cd ../.. && pwd)"
render() {
  docker run --rm "$@" \
    -v "$PWD/10-homepage-config.sh:/docker-entrypoint.d/10-homepage-config.sh:ro" \
    -v "$ROOT/homepage/config.template.js:/etc/nginx/templates/config.js.template:ro" \
    --entrypoint sh "$IMG" -c '/docker-entrypoint.d/10-homepage-config.sh >/dev/null && cat /etc/nginx/homepage-out/config.js'
}
set_out="$(render -e HOME_BASE_PATH=/erickshaw/ -e HOME_CITIZEN_URL=/erickshaw/citizen/ \
  -e HOME_OFFICER_URL=/erickshaw/officer/ -e HOME_SIGNUP_PATH=sign-up -e HOME_DEFAULT_LANG=en)"
echo "$set_out" | grep -q 'BASE_PATH: "/erickshaw/"' || { echo "FAIL: base path"; exit 1; }
echo "$set_out" | grep -q 'CITIZEN_URL: "/erickshaw/citizen/"' || { echo "FAIL: citizen url"; exit 1; }
echo "$set_out" | grep -q 'OFFICER_URL: "/erickshaw/officer/"' || { echo "FAIL: officer url"; exit 1; }
echo "$set_out" | grep -q 'SIGNUP_PATH: "sign-up"' || { echo "FAIL: signup"; exit 1; }
echo "$set_out" | grep -q 'DEFAULT_LANG: "en"' || { echo "FAIL: lang"; exit 1; }
unset_out="$(render)"
echo "$unset_out" | grep -q 'BASE_PATH: "/"' || { echo "FAIL: default base path"; exit 1; }
echo "$unset_out" | grep -q 'OFFICER_URL: "http://localhost:8090/officer/"' || { echo "FAIL: default officer url"; exit 1; }  # default port
port_out="$(render -e CITIZEN_PORT=9080 -e OFFICER_PORT=9090)"
echo "$port_out" | grep -q ':9080/citizen/"' || { echo "FAIL: citizen port"; exit 1; }
echo "$port_out" | grep -q ':9090/officer/"' || { echo "FAIL: officer port"; exit 1; }
echo "$unset_out" | grep -q 'APPLY_URL_TEMPLATE: "{citizen}apply?kind={kind}"' || { echo "FAIL: default apply template"; exit 1; }
echo "homepage config: ok (set and default)"
