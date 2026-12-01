"""SMS adapter (ARCHITECTURE.md §6): the mock until a provider is chosen (``SMS_PROVIDER``)."""

from django.conf import settings

from .base import NotConfigured, SmsSender
from .mock import MockSmsSender
from .providers import BulkSmsBdSender, SendMySmsSender

PROVIDERS: dict[str, type] = {
    "mock": MockSmsSender,
    "bulksmsbd": BulkSmsBdSender,
    "sendmysms": SendMySmsSender,
}


def get_sender() -> SmsSender:
    name = str(getattr(settings, "SMS_PROVIDER", "mock")).lower()
    provider = PROVIDERS.get(name)
    if provider is None:
        raise NotConfigured(f"unknown SMS provider {name!r}")
    return provider()


def sender_name() -> str:
    """The masked sender shown on the phone: setting ``SMS_SENDER_NAME``, else the city code
    (``CITY_CODE``, X2.5)."""
    from apps.core import city, settings_store

    return str(settings_store.get_value("SMS_SENDER_NAME", default="") or city.get_city().code)


__all__ = [
    "BulkSmsBdSender",
    "MockSmsSender",
    "NotConfigured",
    "SendMySmsSender",
    "SmsSender",
    "get_sender",
    "sender_name",
]
