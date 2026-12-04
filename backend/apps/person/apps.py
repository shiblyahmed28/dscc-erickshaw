from django.apps import AppConfig


class PersonConfig(AppConfig):
    name = "apps.person"
    label = "person"
    verbose_name = "ব্যক্তি নিবন্ধন"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from . import timeline

        timeline.register()

        from . import checks, counters, nid_limits  # noqa: F401  (checks: system check)
        from .enums import NidLimitKind

        # X2.6: per-NID counts of the kinds this app can see (e-rickshaws: workflow)
        nid_limits.register_counter(NidLimitKind.DRIVING, counters.driving)
        nid_limits.register_counter(NidLimitKind.GARAGE, counters.garage)
        # X7.1: the charging points this person owns (the charging licence limit)
        nid_limits.register_counter(NidLimitKind.CHARGING, counters.charging)
