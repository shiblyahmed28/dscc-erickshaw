"""Create the development users in Keycloak and Django. Refuses to run unless DEBUG=True."""

from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.iam import access, keycloak_admin
from apps.iam.enums import UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Office, Role, User, UserRole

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
        "rbac": ("super_admin", "ALL", None),
    },
    {
        "email": "officer@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "DSCC Officer",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("officer", "OP_ZONE", "Z3"),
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
        "rbac": ("admin", "ALL", None),
    },
    {
        "email": "operator@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "DSCC Operator",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("operator", "OFFICE", "HQ"),
    },
    {
        "email": "approver.z1@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "Approver Zone 1",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("approver", "OP_ZONE", "Z1"),
    },
    # approval chain users (P3.2), all in operating zone Z3; the senior approver holds a custom role
    # ranked above `approver` so escalation can be tried
    *[
        {
            "email": f"{local}@dscc.local",
            "type": UserType.STAFF,
            "super": False,
            "name": name,
            "actions": ["CONFIGURE_TOTP"],
            "role": None,
            "password": True,
            "rbac": (role, "OP_ZONE", "Z3"),
        }
        for local, name, role in (
            ("reviewer", "DSCC Reviewer", "reviewer"),
            ("inspector", "DSCC Inspector", "inspector"),
            ("traffic", "DSCC Traffic Countersigner", "traffic_countersigner"),
            ("approver", "DSCC Approver", "approver"),
            ("approver.senior", "DSCC Senior Approver", "senior_approver"),
        )
    ],
    {
        "email": "police@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "DSCC Police",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("police", "ALL", None),
    },
    {
        "email": "citizen@example.com",
        "type": UserType.CITIZEN,
        "super": False,
        "name": "Demo Citizen",
        "actions": [],
        "role": None,
        "password": False,
        "rbac": None,
    },
]


class Command(BaseCommand):
    help = "Create the dev users in Keycloak and Django (DEBUG only)."

    @staticmethod
    def _assign_role(user: User, rbac: tuple[str, str, str | None] | None) -> None:
        """Give the dev user its role: all of DSCC, one office, or one operating zone. An existing
        assignment of the same role is moved to the wanted scope."""
        if rbac is None:
            return
        role_code, scope_type, target = rbac
        role = Role.objects.get(code=role_code)
        scope_ids: list[Any] = []
        if scope_type == "OFFICE":
            scope_ids = [Office.objects.get(code=target).pk]
        elif scope_type == "OP_ZONE":
            from apps.geo.models import OpZone

            scope_ids = [OpZone.objects.get(code=target).pk]
        assignment = UserRole.objects.filter(user=user, role=role).first()
        if assignment is None:
            UserRole.objects.create(
                user=user, role=role, scope_type=scope_type, scope_ids=scope_ids
            )
        elif (assignment.scope_type, assignment.scope_ids) != (scope_type, scope_ids):
            assignment.scope_type, assignment.scope_ids = scope_type, scope_ids
            assignment.save(update_fields=["scope_type", "scope_ids", "updated_at"])
        access.bump_user_version(user.pk)

    @staticmethod
    def _ensure_senior_role() -> None:
        """A dev-only role ranked above `approver` (same permissions) to try escalation."""
        from apps.iam.models import RolePermission

        approver = Role.objects.get(code="approver")
        role, _ = Role.objects.get_or_create(
            code="senior_approver",
            defaults={
                "name_bn": "জ্যেষ্ঠ অনুমোদনকারী",
                "name_en": "Senior approver",
                "rank": approver.rank + 10,
                "is_system": False,
            },
        )
        for rp in RolePermission.objects.filter(role=approver):
            RolePermission.objects.get_or_create(role=role, permission=rp.permission)

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_dev_users only runs with DJANGO_DEBUG=true.")
        password = settings.DEV_SEED_PASSWORD
        if len(password) < 12:
            raise CommandError("Set DEV_SEED_PASSWORD (at least 12 characters) in .env.")

        for name in ("seed_geo", "seed_permissions", "seed_roles", "seed_offices"):
            call_command(name, stdout=self.stdout)  # roles must exist before they are assigned

        self._ensure_senior_role()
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
            self._assign_role(user, spec["rbac"])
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
