#!/usr/bin/env bash
# Build a release APK and copy it to mobileapp/dist/ (M5.1). Called by `make mobile-apk-*`:
#   build_apk.sh local               the laptop over USB (then `make mobile-reverse`)
#   build_apk.sh wifi 192.168.1.20   the laptop over Wi-Fi
#   build_apk.sh live                the live server, HTTPS only
# CITIZEN_PORT and KEYCLOAK_HOST_PORT say where the laptop's stack answers.
set -euo pipefail

kind="${1:-}"
host="localhost"
flavor="local"
case "$kind" in
  local) ;;
  wifi)
    host="${2:-}"
    if [[ ! "$host" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
      echo "Give the laptop's address: make mobile-apk-wifi IP=192.168.1.20" >&2
      exit 1
    fi
    ;;
  live) flavor="live" ;;
  *)
    echo "Usage: build_apk.sh local | wifi <ip> | live" >&2
    exit 1
    ;;
esac

cd "$(dirname "$0")/.."

defines=()
if [[ "$flavor" == "local" ]]; then
  defines+=("--dart-define=API_BASE_URL=http://$host:${CITIZEN_PORT:-8080}/api/v1")
  defines+=("--dart-define=KC_ISSUER=http://$host:${KEYCLOAK_HOST_PORT:-8081}/realms/dscc")
fi

if [[ ! -f android/key.properties ]]; then
  echo "WARNING: android/key.properties is missing: signed with the DEBUG key (README.md, Signing)."
fi

bash ../infra/scripts/full-speed.sh "${FLUTTER:-flutter}" build apk --release --flavor "$flavor" "${defines[@]}"

version="$(sed -n 's/^version: *//p' pubspec.yaml)"
apk="dist/dscc-erickshaw-$kind-$version-$(date +%Y%m%d).apk"
mkdir -p dist
cp "build/app/outputs/flutter-apk/app-$flavor-release.apk" "$apk"
echo "APK: mobileapp/$apk"
