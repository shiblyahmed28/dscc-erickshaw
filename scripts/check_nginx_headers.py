#!/usr/bin/env python3
"""X18-T6: the production nginx config keeps its security headers and stays closed.

Reads ``infra/nginx/nginx.prod.conf.template`` and ``infra/nginx/nginx.conf`` (standard library
only). Exits 1 with a list of what is missing: the three headers on both servers, a policy for the
homepage, no wildcard CORS and no version banner."""

import re
import sys
from pathlib import Path

NGINX = Path(__file__).resolve().parent.parent / "infra" / "nginx"


def _locations(conf: str) -> list[tuple[str, str]]:
    """Every ``location`` block of a config, as (its first line, its body)."""
    found = []
    for match in re.finditer(r"^[ \t]*(location .*)\{[ \t]*$", conf, re.MULTILINE):
        depth, end = 1, match.end()
        while depth and end < len(conf):
            depth += {"{": 1, "}": -1}.get(conf[end], 0)
            end += 1
        found.append((match.group(1).strip(), conf[match.end() : end]))
    return found


def main() -> int:
    prod = (NGINX / "nginx.prod.conf.template").read_text(encoding="utf-8")
    base = (NGINX / "nginx.conf").read_text(encoding="utf-8")
    home = (NGINX / "homepage_headers.conf").read_text(encoding="utf-8")
    csp = (NGINX / "csp_spa.conf").read_text(encoding="utf-8")
    problems: list[str] = []
    for header in (
        "X-Content-Type-Options nosniff",
        "X-Frame-Options SAMEORIGIN",
        "Referrer-Policy strict-origin-when-cross-origin",
    ):
        if prod.count(header) < 2:
            problems.append(f"production config: '{header}' is not on both servers")
    shared = (NGINX / "security_headers.conf").read_text(encoding="utf-8")
    for header in ("nosniff", "X-Frame-Options", "Referrer-Policy", "Permissions-Policy"):
        if header not in shared:
            problems.append(f"security_headers.conf lost {header}")
    # B-041: a location with a header of its own inherits none of the server's
    if "include /etc/nginx/security_headers.conf;" not in csp:
        problems.append("csp_spa.conf does not include security_headers.conf")
    for name, body in _locations(prod):
        covered = any(f in body for f in ("security_headers", "homepage_headers", "csp_spa"))
        if "add_header" in body and not covered:
            problems.append(f"{name}: its own add_header drops the security headers")
    if "Content-Security-Policy" not in home or "default-src 'self'" not in home:
        problems.append("the homepage lost its Content-Security-Policy")
    if prod.count("include /etc/nginx/csp_spa.conf;") < 2 or "auth_request /_csp;" not in csp:
        problems.append("the React apps lost their Content-Security-Policy wiring (csp_spa.conf)")
    if "error_page" not in (NGINX / "nginx.prod.common.inc.template").read_text(encoding="utf-8"):
        problems.append("the /_csp location has no fallback: a down backend would block the pages")
    if re.search(r"Access-Control-Allow-Origin\s+\*", prod + base + home):
        problems.append("a wildcard Access-Control-Allow-Origin is set")
    if "server_tokens off" not in base:
        problems.append("server_tokens is not off")
    for p in problems:
        print(f"check-nginx-headers: {p}", file=sys.stderr)
    if not problems:
        print("check-nginx-headers: ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
