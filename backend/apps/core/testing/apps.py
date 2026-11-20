from django.apps import AppConfig


class CoreTestingConfig(AppConfig):
    """Test-only app (installed by config/settings/test.py): a model to prove scoping with."""

    name = "apps.core.testing"
    label = "core_testing"
    default_auto_field = "django.db.models.BigAutoField"
