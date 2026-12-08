"""The DSCC administrator and the police administrator from the environment (X10.4, ADR-X97).

``DSCC_ADMIN_EMAIL`` / ``_PASSWORD`` / ``_NAME`` and ``POLICE_ADMIN_EMAIL`` / ``_PASSWORD`` /
``_NAME``. A pair without an email or a password is skipped. The password follows the super
admin's rule (``seed_super_admin``): temporary and set once, unless ``DEMO_KEEP_PASSWORDS`` is on.
Never printed, logged or audited. Safe to run every time.
"""

import os
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.core import audit
from apps.core.enums import AuditAction
from apps.iam import access
from apps.iam.enums import OrganisationKind, UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.management.commands.seed_super_admin import MIN_PASSWORD, keycloak_login
from apps.iam.models import Role, User, UserRole, organisation_of_kind

# (environment prefix, role, organisation, default name)
ADMINS = (
    ("DSCC_ADMIN", "dscc_admin", OrganisationKind.DSCC, "DSCC administrator"),
    ("POLICE_ADMIN", "police_admin", OrganisationKind.POLICE, "Police administrator"),
)


class Command(BaseCommand):
    help = "Create the DSCC and police administrators from the environment (idempotent)."

    def handle(self, *args: Any, **options: Any) -> None:
        for seed in ("seed_permissions", "seed_roles"):
            call_command(seed, verbosity=0)
        for prefix, role_code, kind, default_name in ADMINS:
            email = os.environ.get(f"{prefix}_EMAIL", "").strip().lower()
            password = os.environ.get(f"{prefix}_PASSWORD", "")
            if not email or not password:
                self.stdout.write(f"{prefix}: not set, skipped")
                continue
            if "@" not in email:
                raise CommandError(f"{prefix}_EMAIL is not an email address.")
            if len(password) < MIN_PASSWORD:
                raise CommandError(
                    f"{prefix}_PASSWORD must have at least {MIN_PASSWORD} characters."
                )
            name = os.environ.get(f"{prefix}_NAME", "").strip() or default_name
            self._one(email, name, password, role_code, kind)

    def _one(self, email: str, name: str, password: str, role_code: str, kind: str) -> None:
        organisation = organisation_of_kind(kind)
        user = User.objects.filter(email__iexact=email).first()
        if user is not None:  # refuse before Keycloak is touched
            if user.user_type != UserType.STAFF:
                raise CommandError(f"{email} exists as a citizen account.")
            if user.organisation_id not in (None, organisation.pk):
                raise CommandError(f"{email} exists in another organisation.")
        try:
            kc_id, kc_state = keycloak_login(email, name, password)
        except (KeycloakAdminError, OSError) as exc:
            raise CommandError(f"Keycloak error: {exc}") from exc
        created = user is None
        if user is None:
            user = User(email=email, user_type=UserType.STAFF, full_name_en=name)
            user.set_unusable_password()
        user.organisation = organisation
        user.keycloak_sub = kc_id
        user.is_staff = True
        user.save()
        role = Role.objects.get(code=role_code)
        if not UserRole.objects.filter(user=user, role=role).exists():
            UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
            audit.record(
                actor=None,
                action=AuditAction.CREATE,
                entity="iam.user_role",
                entity_id=user.pk,
                after={"email": email, "role": role.code, "via": "seed_org_admins"},
                actor_type="SYSTEM",
            )
        access.bump_user_version(user.pk)
        self.stdout.write(
            f"{role_code} {email}: {'created' if created else 'exists'}; Keycloak {kc_state}"
        )
