"""SSLCommerz (cards and other wallets). Settings: PAYMENT_SSLCOMMERZ_ENABLED, _BASE_URL,
_STORE_ID, _STORE_PASSWORD. TODO(PAYMENT-DOCS): session creation, IPN validation and the
validation / transaction-query API are written from SSLCommerz's official documentation."""

from ._real import RealGateway


class SslcommerzGateway(RealGateway):
    channel = "SSLCOMMERZ"
    required = ("BASE_URL", "STORE_ID", "STORE_PASSWORD")
