#!/usr/bin/env bash
# DOC1: the officer app screens A-01..A-04, in English and Bangla, from a running Android emulator
# (frontend/e2e/docs/README.md). Needs the screenshot stack up and set up (make docs-shots), builds
# the `local` app pointed at it, and leaves the images in frontend/e2e/docs/out/mobile/.
#   bash scripts/docs/mobile_shots.sh        # then: bash frontend/e2e/docs/stack.sh zip
# It replaces the app on the emulator and clears the app's data. Without an emulator it records why
# the shots are skipped and ends normally.
set -euo pipefail
cd "$(dirname "$0")/../.."

OUT=$PWD/frontend/e2e/docs/out
ENV_FILE=backups/docs-shots.env
APP=bd.gov.dscc.erickshaw
export ADB=${ADB:-$HOME/Android/Sdk/platform-tools/adb}

env_get() { sed -n "s/^$1=//p" "$ENV_FILE" | tail -1; }
ui() { python3 -I scripts/docs/mobile_ui.py "$@"; }
# the app's own label in one language
label() {
  python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' \
    "mobileapp/lib/l10n/app_$1.arb" "$2"
}
skip_all() {
  mkdir -p "$OUT/results/mobile"
  local id lang
  for id in A-01 A-02 A-03 A-04; do
    for lang in en bn; do
      printf '{"skipped": "%s"}\n' "$1" >"$OUT/results/mobile/$id-$lang.json"
    done
  done
  echo "mobile shots skipped: $1"
  exit 0
}
shot() { # id language
  ui shot "$OUT/mobile/$1-$2.png"
  printf '{"file": "mobile/%s-%s.png", "role": "case_officer", "url": ""}\n' "$1" "$2" \
    >"$OUT/results/mobile/$1-$2.json"
  echo "$1 $2"
}
demo_bar() { "$ADB" shell am broadcast -a com.android.systemui.demo -e command "$@" >/dev/null; }

"$ADB" get-state >/dev/null 2>&1 || skip_all "no Android emulator running"
command -v flutter >/dev/null || skip_all "Flutter is not installed"
[ -f "$ENV_FILE" ] && [ -s "$OUT/context.json" ] || skip_all "the screenshot stack is not set up"

citizen_port=$(env_get CITIZEN_PORT)
keycloak_port=$(env_get KEYCLOAK_HOST_PORT)
(cd mobileapp && flutter build apk --debug --flavor local \
  --dart-define "API_BASE_URL=http://localhost:$citizen_port/api/v1" \
  --dart-define "KC_ISSUER=http://localhost:$keycloak_port/realms/dscc")

mkdir -p "$OUT/mobile" "$OUT/results/mobile"
# 1080x2340, a fixed clock and a full battery; put back when the script ends
restore() {
  demo_bar exit || true
  "$ADB" shell wm size reset || true
}
trap restore EXIT
"$ADB" shell wm size 1080x2340
"$ADB" shell settings put global sysui_demo_allowed 1
demo_bar enter
demo_bar clock -e hhmm 1000
demo_bar battery -e level 100 -e plugged false
demo_bar notifications -e visible false

"$ADB" install -r mobileapp/build/app/outputs/flutter-apk/app-local-debug.apk >/dev/null
"$ADB" reverse "tcp:$citizen_port" "tcp:$citizen_port" >/dev/null
"$ADB" reverse "tcp:$keycloak_port" "tcp:$keycloak_port" >/dev/null

officer=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["staff"]["case_officer"])' \
  "$OUT/context.json")
# the code printed on the plate of the vehicle the web shots show
token=$(bash frontend/e2e/docs/stack.sh dc exec -T backend python manage.py shell -v 0 2>/dev/null <<'PY' | sed -n 's/^QR //p'
from apps.core.demo_data import kit, vehicles
from apps.fleet.models import QrToken

shown = vehicles.registrations(kit.Counts())[3]
print("QR " + QrToken.objects.get(registration=shown, revoked_at__isnull=True).token)
PY
)
[ -n "$token" ] || skip_all "no QR code found for the demo vehicle"

for lang in en bn; do
  "$ADB" shell pm clear "$APP" >/dev/null
  "$ADB" shell pm grant "$APP" android.permission.CAMERA
  "$ADB" shell monkey -p "$APP" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
  language=languageEnglish
  [ "$lang" = bn ] && language=languageBangla
  UI_TIMEOUT=90 ui tap "^$(label "$lang" "$language")\$"
  ui tap "^$(label "$lang" officerTitle)"
  shot A-01 "$lang"

  ui tap "^$(label "$lang" login)"
  # the browser may show its first-run page; it may still hold the session of the last language
  UI_TIMEOUT=60 ui wait 'Mobile number|মোবাইল নম্বর|Stay signed out|Use without' "^$(label "$lang" navScan)\$"
  UI_TIMEOUT=3 ui tap '^Stay signed out$' '^Use without' 2>/dev/null || true
  UI_TIMEOUT=30 ui wait 'Mobile number|মোবাইল নম্বর' "^$(label "$lang" navScan)\$"
  if UI_TIMEOUT=3 ui wait 'Mobile number|মোবাইল নম্বর' 2>/dev/null; then
    ui tap '<EditText>'
    "$ADB" shell input text "$officer"
    "$ADB" shell input keyevent 61 # Tab: the password field, which stays masked
    "$ADB" shell input text "$(env_get DEMO_STAFF_PASSWORD)"
    "$ADB" shell input keyevent 66
  fi

  UI_TIMEOUT=60 ui tap "^$(label "$lang" navScan)\$"
  ui wait "^$(label "$lang" typeToken)\$"
  shot A-02 "$lang"

  ui tap "^$(label "$lang" typeToken)\$"
  "$ADB" shell input text "$token"
  ui tap "^$(label "$lang" openRecord)\$"
  ui wait "^$(label "$lang" fileCase)\$"
  shot A-03 "$lang"

  ui tap "^$(label "$lang" fileCase)\$"
  ui wait "$(label "$lang" caseOffences)"
  ui tap '<CheckBox>' # one offence chosen, nothing is sent
  shot A-04 "$lang"
done
