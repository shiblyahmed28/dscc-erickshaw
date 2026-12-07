#!/usr/bin/env python3
"""X10.2: no hard-coded published port, and every address follows the port variables.

Run by ``make compose-check`` (so also by ``make ci``). Two checks:

1. No tracked code or configuration file names ``localhost:<published port>``. A line that is only
   the fallback for an unset variable says so with the words "default port"; a line that talks to a
   service inside its own container says "internal port". Documents, unit tests
   and the realm import (development defaults, rewritten by ``configure.sh``) are not code that
   has to follow ``.env``.
2. The Compose configuration built from ``.env.example`` with other ports uses those ports in
   every address, and none of the defaults.
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import ports  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = ("8080", "8090", "8081", "8030", "8025", "8088", "9001", "9002", "5433")
LITERAL = re.compile(r"(localhost|127\.0\.0\.1)\\?:(%s)(?!\d)" % "|".join(DEFAULTS))
SKIP = re.compile(
    r"(\.md$|^docs/|^mobileapp/|(^|/)tests?/|(^|/)test_[^/]+\.py$|\.test\.tsx?$"
    r"|^infra/keycloak/realm/|package-lock\.json$|^scripts/check_ports\.py$)"
)
ALLOWED = re.compile(r"default port|internal port")
OTHER = {
    "CITIZEN_PORT": "19080",
    "OFFICER_PORT": "19090",
    "KEYCLOAK_HOST_PORT": "19081",
    "NIDMOCK_PORT": "19030",
    "MAILPIT_UI_PORT": "19025",
    "MINIO_CONSOLE_PORT": "19001",
    "MINIO_API_PORT": "19002",
    "DB_HOST_PORT": "15433",
}


def literal_ports() -> list[str]:
    names = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.splitlines()  # fmt: skip
    found = []
    for name in names:
        if SKIP.search(name) or not (ROOT / name).is_file():
            continue
        try:
            text = (ROOT / name).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if LITERAL.search(line) and not ALLOWED.search(line):
                found.append(f"{name}:{number}: {line.strip()[:100]}")
    return found


def other_ports_config() -> dict:
    clean = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "DOCKER_HOST", "DOCKER_CONFIG")}
    out = subprocess.run(
        ["docker", "compose", "--env-file", ".env.example", "--profile", "app", "--profile", "e2e",
         "config", "--format", "json"],
        cwd=ROOT, env={**clean, **OTHER}, check=True, capture_output=True, text=True,
    ).stdout  # fmt: skip
    return json.loads(out)


def config_problems(config: dict) -> list[str]:
    found = [f"{k}: published {v!r}, expected {OTHER[k]}" for k, v in ports.ports_of(config).items() if v != OTHER[k]]
    found += ports.mismatches(config)
    found += [f"{name} is empty" for name, _l, address, _v in ports.addresses(config) if not address]
    default_address = re.compile(r"localhost:(%s)(?!\d)" % "|".join(DEFAULTS))
    for service, body in config["services"].items():
        for name, value in (body.get("environment") or {}).items():
            if default_address.search(str(value)):
                found.append(f"{service}.{name} keeps a default port with other ports set")
    return found


def main() -> int:
    problems = literal_ports() + config_problems(other_ports_config())
    for line in problems:
        print(f"check-ports: {line}")
    if problems:
        return 1
    print("check-ports: OK (no hard-coded port; every address follows the port variables)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
