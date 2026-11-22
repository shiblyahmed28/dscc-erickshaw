#!/bin/sh
# Create a self-signed certificate for the host in PUBLIC_BASE_URL unless one is already present.
set -eu
dir=/etc/nginx/certs
mkdir -p "$dir"
if [ -s "$dir/tls.crt" ] && [ -s "$dir/tls.key" ]; then
  echo "25-selfsigned-cert: using existing certificate"; exit 0
fi
host="${WEB_PUBLIC_URL:-https://localhost}"
host="${host#*://}"; host="${host%%/*}"; host="${host%%:*}"
case "$host" in
  *[!0-9.]*) san="DNS:$host,DNS:localhost,IP:127.0.0.1" ;;
  *)         san="IP:$host,DNS:localhost,IP:127.0.0.1" ;;
esac
openssl req -x509 -nodes -newkey rsa:2048 -days 825 -keyout "$dir/tls.key" -out "$dir/tls.crt" \
  -subj "/O=DSCC E-Rickshaw/CN=$host" -addext "subjectAltName=$san" >/dev/null 2>&1
chmod 600 "$dir/tls.key"
echo "25-selfsigned-cert: created a self-signed certificate for $host (valid 825 days)"
