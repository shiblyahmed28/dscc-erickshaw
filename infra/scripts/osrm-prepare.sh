#!/usr/bin/env bash
# RD1.1 (`make osrm-prepare`): the road data of the ride module's routing server, made once.
# Downloads the public OpenStreetMap extract of Bangladesh (Geofabrik, ODbL: "© OpenStreetMap
# contributors") and builds it with a bicycle-like profile, the nearest to an e-rickshaw's roads and
# speed. Needs about 300 MB to download, 2 GB of disk and 4 GB of RAM. Run it again for a newer map.
set -euo pipefail
cd "$(dirname "$0")/../.."
URL="${OSRM_EXTRACT_URL:-https://download.geofabrik.de/asia/bangladesh-latest.osm.pbf}"

# On the server: COMPOSE="docker compose --env-file .env.prod -f docker-compose.prod.yml" (DEPLOY.md §28)
read -r -a COMPOSE <<<"${COMPOSE:-docker compose}"
in_osrm() { "${COMPOSE[@]}" --profile ride run --rm --no-deps -T "$@"; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
echo "osrm-prepare: downloading $URL"
curl --fail --location --proto '=https' --output "$work/bangladesh.osm.pbf" "$URL"
echo "osrm-prepare: building the road data (some minutes)"
in_osrm -v "$work:/in:ro" osrm bash -euc '
  cp /in/bangladesh.osm.pbf /data/bangladesh.osm.pbf
  osrm-extract -p /opt/bicycle.lua /data/bangladesh.osm.pbf
  osrm-partition /data/bangladesh.osrm
  osrm-customize /data/bangladesh.osrm
  rm /data/bangladesh.osm.pbf'
echo "osrm-prepare: done. Set OSRM_URL=http://osrm:5000 in the environment file, then:"
echo "  ${COMPOSE[*]} --profile ride up -d osrm && ${COMPOSE[*]} up -d backend"
