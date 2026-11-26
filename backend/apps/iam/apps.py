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

        from django.db.models.signals import post_migrate

        post_migrate.connect(_repair_super_admin, sender=self)

        from .models import Office, Organisation
        from .scoping import register_scope_validator

        register_scope_validator(
            "OFFICE",
            lambda ids: Office.objects.filter(pk__in=ids, is_active=True).count() == len(ids),
        )
        register_scope_validator(
            "MANUFACTURER",
            lambda ids: (
                Organisation.objects.filter(pk__in=ids, kind="MANUFACTURER", is_active=True).count()
                == len(ids)
            ),
        )
        # POLICE_DIVISION: the validator is installed by the police app in W6.1; until then no
        # division id is valid, so such an assignment is refused (fail closed)


def _repair_super_admin(**kwargs: object) -> None:
    """After every ``migrate`` the designated super admin account is put right again (ADR-W-025).
    Never fails a migration: the account may not exist yet, and a migration run backwards leaves
    tables the repair needs half undone (so it does nothing then)."""
    import logging

    from django.db import transaction

    from . import super_admin

    plan = kwargs.get("plan") or []
    if any(backwards for _migration, backwards in plan):  # type: ignore[attr-defined]
        return
    try:
        with transaction.atomic():  # a failed statement must not abort the caller's transaction
            super_admin.ensure()
    except Exception:  # pragma: no cover - a half-migrated database
        logging.getLogger(__name__).warning("super admin repair skipped", exc_info=True)
