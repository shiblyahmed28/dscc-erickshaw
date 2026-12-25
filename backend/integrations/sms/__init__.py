"""SMS adapter (ARCHITECTURE.md §6): the mock until a provider is chosen (``SMS_PROVIDER``).

The real adapter, ``cloudxino``, lives in ``providers.py`` (ADR-X121). The provider is chosen by
``SMS_PROVIDER``; ``mock`` is the default, so nothing reaches a phone until the operator asks for
it.
"""

from django.conf import settings

from .base import NotConfigured, SmsOutcome, SmsResult, SmsSender
from .mock import MockSmsSender
from .providers import BulkSmsBdSender, CloudXinoSender, cloudxino_url_fault

PROVIDERS: dict[str, type] = {
    "mock": MockSmsSender,
    "bulksmsbd": BulkSmsBdSender,
    "cloudxino": CloudXinoSender,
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


def validate_sms_mode(mode: str, *, allow_mock: bool = True) -> None:
    """The real gateway needs its URL, its key and its secret. Refuse to start without them: a
    half-configured gateway would fail every message at the moment it is needed.

    XR-4: an unknown provider name is refused; the key travels only over ``https://``; production
    passes ``allow_mock=False`` unless ``SMS_ALLOW_MOCK=true`` (the mock keeps one-time codes in
    a table and sends no SMS, so a real install must not run it by accident, rule 18)."""
    if mode not in PROVIDERS:
        raise ValueError(f"SMS_PROVIDER must be 'mock' or 'cloudxino', not {mode!r}")
    if mode == "mock":
        if not allow_mock:
            raise ValueError(
                "SMS_PROVIDER=mock sends no text message: use SMS_PROVIDER=cloudxino, or set "
                "SMS_ALLOW_MOCK=true for a demo install."
            )
        return
    if mode != "cloudxino":
        return
    missing = [
        name
        for name in ("SMS_API_URL", "SMS_API_KEY", "SMS_API_SECRET")
        if not str(getattr(settings, name, "") or "").strip()
    ]
    if missing:
        raise ValueError(
            f"SMS_PROVIDER=cloudxino needs {', '.join(missing)} in the environment: the gateway "
            "cannot be reached without them."
        )
    fault = cloudxino_url_fault(str(settings.SMS_API_URL).strip())
    if fault:
        raise ValueError(fault)


__all__ = [
    "BulkSmsBdSender",
    "CloudXinoSender",
    "MockSmsSender",
    "NotConfigured",
    "SmsOutcome",
    "SmsResult",
    "SmsSender",
    "get_sender",
    "sender_name",
    "validate_sms_mode",
]
