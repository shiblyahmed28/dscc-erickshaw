#!/usr/bin/env bash
# X12.7: the whole browser suite under one UI style (`make e2e-style STYLE=nothi FULL=1`).
#
# The style is made the default look for everybody and user switching is turned off, so every page
# of every spec (officer, citizen, homepage) is drawn in that style without touching the specs.
# The two settings are put back when the run ends, however it ends (a trap). The e2e specs still
# run one at a time (they share an officer, a mailbox and the dev database).
#
# Usage: infra/scripts/e2e-style-full.sh <classic|nothi|poth> [playwright arguments, e.g. spec files]
set -euo pipefail
cd "$(dirname "$0")/../.."
STYLE="${1:?usage: e2e-style-full.sh classic|nothi|poth [playwright args]}"
shift
case "$STYLE" in classic | nothi | poth) ;; *) echo "unknown style: $STYLE" >&2; exit 2 ;; esac

DC="docker compose"

run_py() { # run Python in the backend's Django shell
  $DC exec -T backend python manage.py shell -c "$1"
}

SET='from apps.core import settings_store as s
G="appearance"
def put(code, value): s.save_current(code, value, group=G, reason="e2e full-style run")
'
before="$(run_py "from apps.core import settings_store as s
print(s.get_value('UI_STYLE_DEFAULT'), s.get_value('UI_STYLE_USER_SWITCH'))" | tail -1)"
prev_style="${before%% *}"
prev_switch="${before##* }"
echo "e2e-style-full: look before the run: default=$prev_style user_switch=$prev_switch"

restore() {
  run_py "${SET}put('UI_STYLE_DEFAULT', '${prev_style}')
put('UI_STYLE_USER_SWITCH', ${prev_switch})
print('restored')" || echo "e2e-style-full: COULD NOT RESTORE the look; set it in Master settings (appearance)" >&2
}
trap restore EXIT

run_py "${SET}put('UI_STYLE_DEFAULT', '${STYLE}')
put('UI_STYLE_USER_SWITCH', False)
print('set')"

bash infra/scripts/full-speed.sh $DC --profile e2e run --rm -e E2E_STYLE="$STYLE" -e E2E_FULL=1 e2e "$@"
