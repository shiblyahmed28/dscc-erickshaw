"""Rocket. The integration route is unconfirmed (open question in TODO.md): direct merchant API or
through an aggregator. By default Rocket **routes through SSLCommerz** (PAYMENT_ROCKET_ROUTE=
sslcommerz) and is enabled only when PAYMENT_ROCKET_ENABLED=true and SSLCommerz is configured. A
direct route (PAYMENT_ROCKET_ROUTE=direct) needs PAYMENT_ROCKET_BASE_URL and credentials and is a
TODO(PAYMENT-DOCS). When neither route is configured the channel is hidden from payers."""

from django.conf import settings

from ._real import RealGateway
from .sslcommerz import SslcommerzGateway


class RocketGateway(RealGateway):
    channel = "ROCKET"

    def enabled(self) -> bool:
        if not bool(self._setting("ENABLED")):
            return False
        if str(self._setting("ROUTE") or "sslcommerz").lower() == "sslcommerz":
            return SslcommerzGateway().enabled()
        return all(bool(getattr(settings, f"PAYMENT_ROCKET_{s}", "")) for s in ("BASE_URL", "KEY"))
