"""Create the development users in Keycloak and Django. Refuses to run unless DEBUG=True."""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.iam import keycloak_admin
from apps.iam.enums import UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import User

# (email, user_type, django superuser, Keycloak required actions, realm role, has password)
DEV_USERS: list[dict[str, Any]] = [
    {
        "email": "admin@dscc.local",
        "type": UserType.STAFF,
        "super": True,
        "name": "DSCC Admin",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
    },
    {
        "email": "officer@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "DSCC Officer",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
    },
    # DEV/TEST ONLY: skips TOTP so e2e tests can sign in (realm role mfa-exempt-e2e)
    {
        "email": "e2e.officer@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "E2E Officer",
        "actions": [],
        "role": "mfa-exempt-e2e",
        "password": True,
    },
    {
        "email": "citizen@example.com",
        "type": UserType.CITIZEN,
        "super": False,
        "name": "Demo Citizen",
        "actions": [],
        "role": None,
        "password": False,
    },
]


class Command(BaseCommand):
    help = "Create the dev users in Keycloak and Django (DEBUG only)."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_dev_users only runs with DJANGO_DEBUG=true.")
        password = settings.DEV_SEED_PASSWORD
        if len(password) < 12:
            raise CommandError("Set DEV_SEED_PASSWORD (at least 12 characters) in .env.")

        for spec in DEV_USERS:
            email = spec["email"]
            try:
                kc = keycloak_admin.find_user_by_email(email)
                created = kc is None
                if kc is None:
                    kc_id = keycloak_admin.create_user(
                        email=email,
                        first_name=spec["name"],
                        email_verified=True,
                        required_actions=spec["actions"],
                        password=password if spec["password"] else None,
                    )
                else:
                    kc_id = str(kc["id"])
                if spec["role"]:
                    keycloak_admin.assign_realm_role(kc_id, spec["role"])
            except KeycloakAdminError as exc:
                raise CommandError(f"Keycloak error for {email}: {exc}") from exc

            user, _ = User.objects.get_or_create(
                email=email,
                defaults={"user_type": spec["type"], "full_name_en": spec["name"]},
            )
            user.keycloak_sub = kc_id
            user.user_type = spec["type"]
            user.is_staff = user.is_superuser = bool(spec["super"])
            user.set_unusable_password()
            user.save()
            self.stdout.write(
                f"{'created' if created else 'exists '}  {email}  ({spec['type']}"
                f"{', superuser' if spec['super'] else ''}"
                f"{', mfa-exempt-e2e' if spec['role'] else ''})"
            )
        self.stdout.write(
            "Password for the staff dev users = DEV_SEED_PASSWORD from .env. "
            "admin@ and officer@ must enrol TOTP at first login; "
            "the citizen logs in with an emailed code."
        )
