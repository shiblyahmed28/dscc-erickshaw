#!/usr/bin/env python3
"""Every setting the backend reads from the environment must reach the production containers.

X10.6: ``PUBLIC_BASE_URL`` was never passed, so QR codes and e-mail links of a production install
pointed at localhost, and nothing failed. A new setting is either passed on in
docker-compose.prod.yml or named below with the reason it is not.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NOT_PASSED = {
    # development and tests only
    "ALLOW_PURGE": "the purge of demo data never runs in production",
    "AUDIT_RAISE_ON_FAILURE": "follows DEBUG",
    "CITIZEN_PORT": "only builds the development default addresses",
    "OFFICER_PORT": "only builds the development default addresses",
    "KEYCLOAK_HOST_PORT": "only builds the development default addresses",
    "MINIO_API_PORT": "only builds the development default addresses",
    "MAILPIT_SMTP_HOST": "the development mail catcher",
    "MAILPIT_SMTP_PORT": "the development mail catcher",
    "DEV_SEED_PASSWORD": "seed_dev_users needs DEBUG",
    "NID_MOCK_DELAY_SECONDS": "the in-process mock of development",
    "KEYCLOAK_EXTRA_ISSUERS": "a phone on the developer's Wi-Fi; production settings refuse it",
    # given to the demo-seed service only
    "DEMO_STAFF_PASSWORD": "demo-seed service",
    "DEMO_SHEET_DIR": "demo-seed service",
    # the default is the value a production install uses
    "KEYCLOAK_MOBILE_CLIENT_ID": "the realm's own client name",
    "KEYCLOAK_OFFICER_LONG_CLIENT_ID": "the realm's own client name",
    "KEYCLOAK_CITIZEN_MOBILE_CLIENT_ID": "the realm's own client name",
    "NIDMOCK_TIMEOUT_SECONDS": "mock only",
    "COUNTER_ACCOUNTS_ENABLED": "always on",
    "OTP_MAX_PER_IP_PER_HOUR": "the built-in limit",
    "SIGNUP_MAX_PER_IP_PER_HOUR": "the built-in limit",
}

READ = re.compile(r"""\benv(?:\.\w+)?\(\s*["']([A-Z][A-Z0-9_]+)["']""")


def main() -> int:
    read: set[str] = set()
    for path in (ROOT / "backend" / "config").rglob("*.py"):
        read |= set(READ.findall(path.read_text(encoding="utf-8")))
    compose = (ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8")
    anchors = compose.split("\nservices:\n", 1)[0]  # the shared environment blocks
    passed = set(re.findall(r"^  ([A-Z][A-Z0-9_]+):", anchors, re.MULTILINE))
    missing = sorted(read - passed - set(NOT_PASSED))
    stale = sorted(set(NOT_PASSED) & passed)
    for name in missing:
        print(f"check-prod-env: {name} is read by the settings but not passed in production")
    for name in stale:
        print(f"check-prod-env: {name} is passed now; remove it from NOT_PASSED")
    if missing or stale:
        return 1
    print(f"check-prod-env: OK ({len(passed & read)} settings reach production)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
