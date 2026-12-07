#!/usr/bin/env python3
"""X10.2: print the active ports and addresses (``make ports``).

Reads ``docker compose config --format json`` on stdin, so it sees exactly what Compose will run
(the ``.env`` file, the shell and the defaults). Only ports and addresses are printed.

A development address that still says another port than the one published (a line left over in
``.env``) is reported, because it would silently win over the port variable.

``--shell`` prints the ports as ``NAME=value`` lines for a script to ``eval``.
"""

import json
import sys
from urllib.parse import urlsplit

LOCAL = {"localhost", "127.0.0.1"}


def published(config: dict, service: str, target: int) -> str:
    for port in config.get("services", {}).get(service, {}).get("ports", []):
        if port.get("target") == target:
            return str(port.get("published", ""))
    return ""


def env(config: dict, service: str, name: str) -> str:
    return str(config.get("services", {}).get(service, {}).get("environment", {}).get(name) or "")


def ports_of(config: dict) -> dict[str, str]:
    return {
        "CITIZEN_PORT": published(config, "nginx", 80),
        "OFFICER_PORT": published(config, "nginx", 8090),
        "KEYCLOAK_HOST_PORT": published(config, "keycloak", 8080),
        "NIDMOCK_PORT": published(config, "nidmock", 8000),
        "MAILPIT_UI_PORT": published(config, "mailpit", 8025),
        "MINIO_CONSOLE_PORT": published(config, "minio", 9001),
        "MINIO_API_PORT": published(config, "minio", 9000),
        "DB_HOST_PORT": published(config, "db", 5432),
    }


def addresses(config: dict) -> list[tuple[str, str, str, str]]:
    """(variable, label, address, the port variable it belongs to)."""
    return [
        ("CITIZEN_BASE_URL", "Citizen portal", env(config, "backend", "CITIZEN_BASE_URL"), "CITIZEN_PORT"),
        ("OFFICER_BASE_URL", "Officer portal", env(config, "backend", "OFFICER_BASE_URL"), "OFFICER_PORT"),
        ("PUBLIC_BASE_URL", "API and callbacks", env(config, "backend", "PUBLIC_BASE_URL"), "CITIZEN_PORT"),
        ("KEYCLOAK_PUBLIC_URL", "Keycloak", env(config, "backend", "KEYCLOAK_PUBLIC_URL"), "KEYCLOAK_HOST_PORT"),
        ("VITE_KEYCLOAK_URL", "Keycloak (browser apps)", env(config, "frontend", "VITE_KEYCLOAK_URL"), "KEYCLOAK_HOST_PORT"),
        ("NIDMOCK_PUBLIC_URL", "Mock NID portal", env(config, "nginx", "NIDMOCK_PUBLIC_URL"), "NIDMOCK_PORT"),
        ("S3_PUBLIC_ENDPOINT", "File downloads", env(config, "backend", "S3_PUBLIC_ENDPOINT"), "MINIO_API_PORT"),
        ("HOME_CITIZEN_URL", "Homepage -> citizen", env(config, "nginx", "HOME_CITIZEN_URL"), "CITIZEN_PORT"),
        ("HOME_OFFICER_URL", "Homepage -> officer", env(config, "nginx", "HOME_OFFICER_URL"), "OFFICER_PORT"),
    ]


def mismatches(config: dict) -> list[str]:
    ports = ports_of(config)
    out = []
    for name, _label, address, variable in addresses(config):
        parts = urlsplit(address)
        port = ports.get(variable, "")
        if parts.hostname in LOCAL and port and str(parts.port or 80) != port:
            out.append(
                f"{name} uses port {parts.port or 80} but {variable} is {port}: "
                f"empty the {name} line in .env"
            )
    return out


def main(argv: list[str]) -> int:
    config = json.load(sys.stdin)
    ports = ports_of(config)
    if "--shell" in argv:
        for name, value in ports.items():
            if value.isdigit():
                print(f"{name}={value}")
        return 0
    rows = [(label, address) for _n, label, address, _v in addresses(config) if address]
    rows += [
        ("Mailpit inbox", f"http://localhost:{ports['MAILPIT_UI_PORT']}"),
        ("MinIO console", f"http://localhost:{ports['MINIO_CONSOLE_PORT']}"),
        ("PostgreSQL", f"localhost:{ports['DB_HOST_PORT']}"),
    ]
    print("Active addresses:")
    for label, address in rows:
        print(f"  {label:<24} {address}")
    for line in mismatches(config):
        print(f"WARNING: {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
