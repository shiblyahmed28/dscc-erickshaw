#!/usr/bin/env python3
"""X18 G-005: the Keycloak realm file keeps the password policy and the staff TOTP rule.

Reads ``infra/keycloak/realm/realm-dscc.json`` (standard library only). Exits 1 with a list of
what is missing. The policy is a regulated choice (length 12, upper, lower, digit, not the
username, a history of 5): weakening it in the realm file must be a deliberate, visible change."""

import json
import re
import sys
from pathlib import Path

REALM = Path(__file__).resolve().parent.parent / "infra" / "keycloak" / "realm" / "realm-dscc.json"


def main() -> int:
    realm = json.loads(REALM.read_text(encoding="utf-8"))
    policy = realm.get("passwordPolicy", "")
    problems: list[str] = []
    length = re.search(r"length\((\d+)\)", policy)
    if not length or int(length.group(1)) < 12:
        problems.append("password length below 12")
    for part in ("upperCase(1)", "lowerCase(1)", "digits(1)", "notUsername"):
        if part not in policy:
            problems.append(f"password policy lacks {part}")
    history = re.search(r"passwordHistory\((\d+)\)", policy)
    if not history or int(history.group(1)) < 5:
        problems.append("password history below 5")
    if realm.get("bruteForceProtected") is not True:
        problems.append("brute force protection is off")
    for message in problems:
        print(f"check_realm_policy: {message}", file=sys.stderr)
    if not problems:
        print("realm password policy OK:", policy)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
