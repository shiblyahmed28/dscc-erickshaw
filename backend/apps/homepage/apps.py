from django.apps import AppConfig


class HomepageConfig(AppConfig):
    """The public homepage's content (X10.8, ADR-X119): pages, blocks, media and notices an
    administrator edits as a draft, and the published versions the static site renders. The static
    shell lives in ``homepage/`` at the repository root; this app is its content server."""

    name = "apps.homepage"
    label = "homepage"
    verbose_name = "হোমপেজ"
    default_auto_field = "django.db.models.BigAutoField"
