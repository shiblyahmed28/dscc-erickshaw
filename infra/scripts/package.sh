#!/usr/bin/env bash
# Builds the deployment archive: everything docker-compose.prod.yml needs to build and run, and
# nothing else (no .git, no node_modules, no build output, no .env files, no backups, no mobile app).
#   infra/scripts/package.sh [version]     ->  dist-release/dscc-erickshaw-<version>.zip
set -euo pipefail
cd "$(dirname "$0")/../.."
VERSION="${1:-$(git describe --tags --always 2>/dev/null || date +%Y%m%d)}"
OUT="dist-release/dscc-erickshaw-${VERSION}.zip"
mkdir -p dist-release
rm -f "$OUT"
zip -r -q "$OUT" . \
  -x '.git/*' '*/.git/*' '.env' '.env.*' '!.env.prod.example' \
  -x '*/node_modules/*' 'node_modules/*' 'dist/*' 'frontend/dist/*' 'frontend/coverage/*' \
  -x 'frontend/pw-shots/*' 'frontend/pw-out/*' 'frontend/playwright-report/*' 'frontend/test-results/*' \
  -x 'backend/htmlcov/*' 'backend/coverage.xml' 'backend/staticfiles/*' '*/__pycache__/*' \
  -x '*.pyc' '.mypy_cache/*' '.ruff_cache/*' '.pytest_cache/*' '*/.pytest_cache/*' \
  -x 'admin_credentials.md' '*/.mypy_cache/*' '*/.ruff_cache/*' '*.zip' 'backups/*' 'dist-release/*' 'claude-code-autopilot/*' '.claude/*' 'docs/geo/source/*' \
  -x '.venv/*' '*/.venv/*' '.tools/*' 'test-results/*' '*/.env' 'mobileapp/*'
# the example file is excluded by '.env.*' above: add it back explicitly
zip -q "$OUT" .env.prod.example
echo "wrote $OUT ($(du -h "$OUT" | cut -f1)); sha256:"
sha256sum "$OUT"
