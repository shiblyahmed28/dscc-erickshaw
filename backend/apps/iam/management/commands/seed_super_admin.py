"""Create or update the super administrator from the environment (W1.1, ADR-W-001).

Reads ``SUPER_ADMIN_EMAIL``, ``SUPER_ADMIN_PASSWORD`` and optionally ``SUPER_ADMIN_NAME``. Without
an email or a password it does nothing (so a stack without the setting still starts). The user is
created in Keycloak with that password (permanent; TOTP is still enrolled at the first sign-in) and
in Django with the ``super_admin`` role in the DSCC organisation. Run again, it sets the Keycloak
password to the current value, so changing ``.env`` and recreating the one-shot service rotates it.
The password is read from the environment only and is never printed, logged or audited.
"""

import os
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.core import audit
from apps.core.enums import AuditAction
from apps.iam import access, keycloak_admin, super_admin
from apps.iam.enums import OrganisationKind, UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Role, User, UserRole, organisation_of_kind

MIN_PASSWORD = 12


class Command(BaseCommand):
    help = "Create or update the super admin from SUPER_ADMIN_EMAIL / SUPER_ADMIN_PASSWORD."

    def handle(self, *args: Any, **options: Any) -> None:
        email = os.environ.get("SUPER_ADMIN_EMAIL", "").strip().lower()
        password = os.environ.get("SUPER_ADMIN_PASSWORD", "")
        name = os.environ.get("SUPER_ADMIN_NAME", "").strip() or "Super administrator"
        if not password:
            # nothing to create in Keycloak, but the designated account (admin@dscc.local unless
            # SUPER_ADMIN_EMAIL says otherwise) must always hold the role (ADR-W-025)
            for seed in ("seed_permissions", "seed_roles"):
                call_command(seed, stdout=self.stdout)
            state = super_admin.ensure()
            self.stdout.write(
                f"super admin {super_admin.designated_email()}: {state} "
                "(no SUPER_ADMIN_PASSWORD: Keycloak not touched)"
            )
            return
        if "@" not in email:
            raise CommandError("Set SUPER_ADMIN_EMAIL to the super admin's email address.")
        if len(password) < MIN_PASSWORD:
            raise CommandError(
                f"SUPER_ADMIN_PASSWORD must have at least {MIN_PASSWORD} characters."
            )

        for seed in ("seed_permissions", "seed_roles"):
            call_command(seed, stdout=self.stdout)  # the role must exist before it is assigned
        try:
            kc = keycloak_admin.find_user_by_email(email)
            if kc is None:
                kc_id = keycloak_admin.create_user(
                    email=email,
                    first_name=name,
                    email_verified=True,
                    required_actions=["CONFIGURE_TOTP"],
                    password=password,
                )
                kc_state = "created"
            else:
                kc_id = str(kc["id"])
                if not User.objects.filter(email__iexact=email, user_type=UserType.CITIZEN):
                    keycloak_admin.unmark_citizen(kc_id)
                keycloak_admin.reset_password(kc_id, password, temporary=False)
                kc_state = "password updated"
        except (KeycloakAdminError, OSError) as exc:
            raise CommandError(f"Keycloak error: {exc}") from exc

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "user_type": UserType.STAFF,
                "full_name_en": name,
                "organisation": organisation_of_kind(OrganisationKind.DSCC),
            },
        )
        if user.user_type != UserType.STAFF:
            raise CommandError(f"{email} exists as a citizen account.")
        if user.organisation is None or user.organisation.kind != OrganisationKind.DSCC:
            raise CommandError(
                f"{email} exists in another organisation; the super admin is DSCC's."
            )
        user.keycloak_sub = kc_id
        user.is_staff = user.is_superuser = True
        if created:
            user.set_unusable_password()
        user.save()
        role = Role.objects.get(code="super_admin")
        if not UserRole.objects.filter(user=user, role=role).exists():
            UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
            audit.record(
                actor=None,
                action=AuditAction.CREATE,
                entity="iam.user_role",
                entity_id=user.pk,
                after={"email": email, "role": role.code, "via": "seed_super_admin"},
                actor_type="SYSTEM",
            )
        access.bump_user_version(user.pk)
        super_admin.ensure()  # also re-opens an ended role and re-activates the account
        self.stdout.write(
            f"super admin {email}: {'created' if created else 'exists'}; Keycloak {kc_state}"
        )
