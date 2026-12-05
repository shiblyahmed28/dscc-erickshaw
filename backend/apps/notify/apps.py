"""Notifications: templates, event rules, messages (P3.6)."""

from django.apps import AppConfig
from django.core.exceptions import ImproperlyConfigured


class NotifyConfig(AppConfig):
    name = "apps.notify"
    label = "notify"
    verbose_name = "বিজ্ঞপ্তি"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from django.conf import settings

        from integrations.sms import validate_sms_mode

        # X8.2: the real gateway needs its URL, its user and its key. Refuse to start without
        # them: a half-configured gateway fails every message at the moment it is needed.
        try:
            validate_sms_mode(str(getattr(settings, "SMS_PROVIDER", "mock") or "mock"))
        except ValueError as exc:
            raise ImproperlyConfigured(str(exc)) from exc

        from . import subscribers

        subscribers.register()
