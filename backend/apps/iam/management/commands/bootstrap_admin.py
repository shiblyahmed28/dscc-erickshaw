"""Create the first administrator of a fresh installation (Keycloak + Django, role super_admin).

Reads ``BOOTSTRAP_ADMIN_EMAIL``, ``BOOTSTRAP_ADMIN_NAME`` and ``BOOTSTRAP_ADMIN_PASSWORD`` from the
environment (or ``--email`` / ``--name``; the password only from the environment, never from the
command line). The password is temporary: Keycloak asks for a new one and for TOTP at the first
sign-in. Safe to run again: an existing user is left as it is. Unlike ``seed_dev_users`` this
runs with DEBUG off. The password is never printed or logged.
"""

import os
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.iam import access, keycloak_admin
from apps.iam.enums import UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Role, User, UserRole

MIN_PASSWORD = 12


class Command(BaseCommand):
    help = "Create the first super admin from BOOTSTRAP_ADMIN_* (idempotent)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--email", default=os.environ.get("BOOTSTRAP_ADMIN_EMAIL", ""))
        parser.add_argument(
            "--name", default=os.environ.get("BOOTSTRAP_ADMIN_NAME", "Administrator")
        )

    def handle(self, *args: Any, **options: Any) -> None:
        email = str(options["email"]).strip().lower()
        name = str(options["name"]).strip() or "Administrator"
        password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "")
        if "@" not in email:
            raise CommandError("Set BOOTSTRAP_ADMIN_EMAIL to the administrator's email address.")

        existing = User.objects.filter(email__iexact=email).first()
        if existing is not None and existing.keycloak_sub:
            self.stdout.write(f"exists   {email} (nothing changed)")
            return
        if len(password) < MIN_PASSWORD:
            raise CommandError(
                f"Set BOOTSTRAP_ADMIN_PASSWORD (at least {MIN_PASSWORD} characters); "
                "it is temporary and must be changed at the first sign-in."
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
                    required_actions=["UPDATE_PASSWORD", "CONFIGURE_TOTP"],
                    temporary_password=password,
                )
            else:
                kc_id = str(kc["id"])
                keycloak_admin.unmark_citizen(kc_id)  # this login becomes staff (ADR-W-033)
        except KeycloakAdminError as exc:
            raise CommandError(f"Keycloak error: {exc}") from exc

        user, _ = User.objects.get_or_create(
            email=email, defaults={"user_type": UserType.STAFF, "full_name_en": name}
        )
        user.keycloak_sub = kc_id
        user.user_type = UserType.STAFF
        user.is_staff = user.is_superuser = True
        user.set_unusable_password()
        user.save()
        role = Role.objects.get(code="super_admin")
        if not UserRole.objects.filter(user=user, role=role).exists():
            UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
        access.bump_user_version(user.pk)
        self.stdout.write(
            f"created  {email} (super admin). Sign in at /officer/; you will be asked to set a "
            "new password and enrol TOTP."
        )
