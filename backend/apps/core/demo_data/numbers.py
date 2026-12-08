"""The mobile numbers of the demo people (X10.4).

A Bangladeshi mobile number must look real to pass validation, so an invented one may belong to
somebody. Every demo number therefore starts with one fixed block, and a demonstration install
with a real SMS gateway never texts that block (``notify.sms.queue``).
"""

import re

DEMO_MOBILE_PREFIX = "013000"


def demo_mobile(index: int) -> str:
    return f"{DEMO_MOBILE_PREFIX}{index:05d}"


def is_demo_mobile(number: str) -> bool:
    digits = re.sub(r"\D", "", str(number or ""))
    if digits.startswith("880"):
        digits = "0" + digits[3:]
    return digits.startswith(DEMO_MOBILE_PREFIX)
