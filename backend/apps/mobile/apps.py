from django.apps import AppConfig


class MobileConfig(AppConfig):
    """The thin officer API of the mobile app (ADR-M04). No models: it reuses other apps'
    services and selectors. Citizens use ``/api/v1/citizen/``."""

    name = "apps.mobile"
    label = "mobile"
    verbose_name = "মোবাইল অ্যাপ"
