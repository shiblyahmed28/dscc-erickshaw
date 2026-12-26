"""The password and the current one-time code of a login of the LOCAL test system (`dscc-qa`).

Run it in your own terminal: ``make qa-login LOGIN=demo.officer@demo.example``. It reads the
git-ignored ``.env.qa`` of this machine and writes nothing. It knows no other installation.
"""

import hashlib
import hmac
import struct
import sys
import time
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / ".env.qa"


def totp(key: bytes, now: int) -> str:
    """RFC 6238 with Keycloak's defaults: SHA-1, 6 digits, 30 seconds."""
    digest = hmac.new(key, struct.pack(">Q", now // 30), hashlib.sha1).digest()
    start = digest[-1] & 15
    number = struct.unpack(">I", digest[start : start + 4])[0] & 0x7FFFFFFF
    return f"{number % 10**6:06d}"


def main() -> int:
    if len(sys.argv) != 2 or "@" not in sys.argv[1]:
        print("usage: make qa-login LOGIN=demo.officer@demo.example", file=sys.stderr)
        return 2
    if not ENV_FILE.exists():
        print("there is no .env.qa here: run `make qa-up` first", file=sys.stderr)
        return 1
    env = dict(
        line.split("=", 1)
        for line in ENV_FILE.read_text().splitlines()
        if "=" in line and not line.startswith("#")
    )
    login = sys.argv[1]
    key = "DEMO_STAFF_PASSWORD" if login.endswith("@demo.example") else "DEV_SEED_PASSWORD"
    now = int(time.time())
    print(f"login:    {login}")
    print(f"password: {env[key]}")
    print(f"code:     {totp(env['QA_TOTP_SECRET'].encode(), now)}  ({30 - now % 30} s left)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
