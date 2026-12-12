from django.apps import AppConfig


class TagsConfig(AppConfig):
    """Smart plates and chassis chips (X13): the DSCC tag registry, the keys (by reference), and
    the checks of a tap or a read. The business meaning (a chip on a chassis, a plate on a
    registration) is added by X13.2 and X13.3; this app knows tags and proves them."""

    name = "apps.tags"
    label = "tags"
    verbose_name = "স্মার্ট প্লেট ও চেসিস চিপ"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core import events

        from . import plates

        # X13.3: a new registration's plate tags are drawn when it is issued (setting-dependent)
        events.subscriber("registration.issued", asynchronous=True)(plates.on_registration_issued)
