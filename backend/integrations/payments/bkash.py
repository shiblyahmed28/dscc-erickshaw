"""bKash. Settings: PAYMENT_BKASH_ENABLED, _BASE_URL, _APP_KEY, _APP_SECRET, _USERNAME, _PASSWORD.
TODO(PAYMENT-DOCS): token grant, create / execute / query payment and callback validation are
written from bKash's official merchant documentation, not from memory."""

from ._real import RealGateway


class BkashGateway(RealGateway):
    channel = "BKASH"
    required = ("BASE_URL", "APP_KEY", "APP_SECRET", "USERNAME", "PASSWORD")
