from django.apps import AppConfig


class IamConfig(AppConfig):
    name = "apps.iam"
    label = "iam"
    verbose_name = "পরিচয় ও অধিকার"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self) -> None:
        from apps.core.permissions import register_checker, register_super_admin_check

        from .selectors import has_permission, is_super_admin

        register_checker(has_permission)
        register_super_admin_check(is_super_admin)

        from .models import Office
        from .scoping import register_scope_validator

        register_scope_validator(
            "OFFICE",
            lambda ids: Office.objects.filter(pk__in=ids, is_active=True).count() == len(ids),
        )
