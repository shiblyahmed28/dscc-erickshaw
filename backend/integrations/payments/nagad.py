"""Nagad. Settings: PAYMENT_NAGAD_ENABLED, _BASE_URL, _MERCHANT_ID, _MERCHANT_PRIVATE_KEY,
_PG_PUBLIC_KEY. TODO(PAYMENT-DOCS): the encrypted initialise / complete / verify exchange is written
from Nagad's official merchant documentation, not from memory."""

from ._real import RealGateway


class NagadGateway(RealGateway):
    channel = "NAGAD"
    required = ("BASE_URL", "MERCHANT_ID", "MERCHANT_PRIVATE_KEY", "PG_PUBLIC_KEY")
