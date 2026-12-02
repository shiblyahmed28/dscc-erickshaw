from django.apps import AppConfig


class LicensingConfig(AppConfig):
    """The shared licensing engine (X3.1): one licence record for every module."""

    name = "apps.licensing"
    label = "licensing"
    verbose_name = "লাইসেন্স"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.person import nid_limits

        from . import application_issue, selectors

        application_issue.register()  # X3.2: the SYSTEM stage action ISSUE_LICENCE
        # X3.2: active licences count toward the per-NID licence limits (X2.6)
        for kind in ("DRIVING", "GARAGE", "CHARGING", "MANUFACTURER"):
            nid_limits.register_part(kind, selectors.active_licences_counter(kind))
