#!/bin/sh
# H1: render the public homepage's runtime configuration.
#
# The homepage's `config.js` holds the URLs of the portals (the citizen portal, the officer portal)
# and the base path the site is served under. It is **generated** when the container starts, from
# the HOME_* environment variables, so one set of files works in development ("/") and in production
# ("/erickshaw/").
#
# The template is read from /etc/nginx/templates/config.js.template and the result is written to
# /usr/share/nginx/homepage/config.js. The mount of the homepage is read-only, so the file is
# written to a writable copy first and then moved into place with a bind-mount of the file itself.
#
# If a variable is not set, its development default is used, so a missing variable never leaves an
# empty URL in the page.
set -eu

template=/etc/nginx/templates/config.js.template
out=/etc/nginx/homepage-out/config.js

if [ ! -f "$template" ]; then
  echo "10-homepage-config: no template, the homepage keeps its committed config.js"
  exit 0
fi

mkdir -p /etc/nginx/homepage-out

: "${HOME_BASE_PATH:=/}"
: "${HOME_CITIZEN_URL:=http://localhost:${CITIZEN_PORT:-8080}/citizen/}"
: "${HOME_OFFICER_URL:=http://localhost:${OFFICER_PORT:-8090}/officer/}"
: "${HOME_SIGNUP_PATH:=register}"
# (a "}" inside ${VAR:=...} ends the expansion early, so this default is set by hand)
if [ -z "${HOME_APPLY_URL_TEMPLATE:-}" ]; then
  HOME_APPLY_URL_TEMPLATE='{citizen}apply?kind={kind}'
fi
: "${HOME_DEFAULT_LANG:=bn}"
: "${HOME_UI:=classic}"
export HOME_BASE_PATH HOME_CITIZEN_URL HOME_OFFICER_URL HOME_SIGNUP_PATH \
  HOME_APPLY_URL_TEMPLATE HOME_DEFAULT_LANG HOME_UI

envsubst '${HOME_BASE_PATH} ${HOME_CITIZEN_URL} ${HOME_OFFICER_URL} ${HOME_SIGNUP_PATH} ${HOME_APPLY_URL_TEMPLATE} ${HOME_DEFAULT_LANG} ${HOME_UI}' \
  < "$template" > "$out"

# The homepage directory is mounted read-only, so the rendered file lives on its own and is served
# from there: the nginx configuration points /config.js at this copy.
echo "10-homepage-config: the homepage configuration is ready (base path ${HOME_BASE_PATH})"
