#!/usr/bin/env bash
# Does the live server have what the app needs? (M6.1) Read-only: public addresses, no sign-in.
#   bash mobileapp/tool/live_check.sh                     the live server of the `live` flavor
#   bash mobileapp/tool/live_check.sh https://host/path   another server
# Each failed line says what to do on the server (mobileapp/README.md, Live server).
set -uo pipefail

base="${1:-https://spectrumbd.net/erickshaw}"
base="${base%/}"
api="$base/api/v1"
issuer="$base/auth/realms/dscc"
redirect="bd.gov.dscc.erickshaw%3A%2Foauthredirect" # lib/core/auth/auth_gateway.dart
failed=0

ok() { printf 'ok    %s\n' "$1"; }
bad() {
  printf 'FAIL  %s\n      -> %s\n' "$1" "$2"
  failed=$((failed + 1))
}
status() { curl -s -m 20 -o /dev/null -w '%{http_code}' "$1"; }

if [[ "$base" != https://* ]]; then
  bad "HTTPS" "the live app opens https addresses only"
fi

body="$(curl -s -m 20 "$api/mobile/health/")"
if [[ "$body" == *'"service":"dscc-mobile"'* ]]; then
  ok "the server part of the app answers"
else
  bad "$api/mobile/health/" "deploy the current version on the server (DEPLOY.md, upgrade)"
fi

# without a sign-in an address that exists answers 401, a missing one 404
for path in mobile/me/ mobile/dashboard/ mobile/tasks/ citizen/home/ citizen/my-applications/ \
  citizen/my-payments/ citizen/mine/; do
  code="$(status "$api/$path")"
  if [[ "$code" == 401 ]]; then
    ok "/$path"
  else
    bad "/$path answers $code, expected 401" "deploy the current version on the server (DEPLOY.md, upgrade)"
  fi
done

config="$(curl -s -m 20 "$issuer/.well-known/openid-configuration")"
if [[ "$config" == *"\"issuer\":\"$issuer\""* ]]; then
  ok "the sign-in server names the address the app expects"
else
  bad "sign-in address" "KEYCLOAK_PUBLIC_URL on the server must give $issuer"
fi

# a known client with the app's redirect shows the sign-in page (200); anything else is 400
for client in officer-mobile citizen-mobile; do
  code="$(status "$issuer/protocol/openid-connect/auth?client_id=$client&response_type=code&scope=openid&redirect_uri=$redirect&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256")"
  if [[ "$code" == 200 ]]; then
    ok "sign-in page of $client"
  else
    bad "sign-in page of $client answers $code" "on the server: run the keycloak-config service again (DEPLOY.md §21)"
  fi
done

# a phone needs the whole certificate chain; a browser on a laptop may hide a missing one
host="${base#https://}"
host="${host%%/*}"
name="${host%%:*}"
port=443
[[ "$host" == *:* ]] && port="${host##*:}"
chain="$(openssl s_client -connect "$name:$port" -servername "$name" -showcerts </dev/null 2>/dev/null)"
count="$(grep -c 'BEGIN CERTIFICATE' <<<"$chain")"
if grep -q 'Verify return code: 0 (ok)' <<<"$chain" && [[ "$count" -ge 2 ]]; then
  ok "certificate chain ($count certificates)"
else
  bad "certificate chain ($count sent)" "nginx must serve the full chain (fullchain.pem)"
fi
if openssl x509 -checkend $((14 * 86400)) -noout <<<"$chain" >/dev/null 2>&1; then
  ok "the certificate is valid for more than 14 days"
else
  bad "the certificate ends within 14 days" "renew it on the server"
fi

# an authenticator code lives for 30 seconds: a slow server refuses good codes
served="$(curl -sI -m 20 "$api/mobile/health/" | tr -d '\r' | sed -n 's/^[Dd]ate: *//p')"
if [[ -n "$served" ]]; then
  diff=$(($(date +%s) - $(date -d "$served" +%s)))
  diff="${diff#-}"
  if [[ "$diff" -le 10 ]]; then
    ok "server clock ($diff s from this computer's)"
  else
    bad "server clock is $diff s away from this computer's" "switch on time synchronisation (timedatectl) on the one that is wrong"
  fi
else
  bad "server clock" "the server sent no Date header"
fi

echo
if [[ "$failed" -eq 0 ]]; then
  echo "All checks passed."
else
  echo "$failed check(s) failed."
  exit 1
fi
