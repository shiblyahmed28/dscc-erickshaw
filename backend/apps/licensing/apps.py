from django.apps import AppConfig


class LicensingConfig(AppConfig):
    """The shared licensing engine (X3.1): one licence record for every module."""

    name = "apps.licensing"
    label = "licensing"
    verbose_name = "লাইসেন্স"
    default_auto_field = "django.db.models.BigAutoField"
