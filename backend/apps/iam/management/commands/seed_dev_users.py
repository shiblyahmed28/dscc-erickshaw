"""Create the development users in Keycloak and Django. Refuses to run unless DEBUG=True."""

from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.iam import access, keycloak_admin
from apps.iam.enums import OrganisationKind, UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Office, Organisation, Role, User, UserRole, organisation_of_kind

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
        "rbac": ("officer", "ALL", None),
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
        "rbac": ("dscc_admin", "ALL", None),
    },
    # DEV/TEST ONLY: a second administrator, for steps one person may not do alone (RD1.1)
    {
        "email": "e2e.second@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "E2E Second Administrator",
        "actions": [],
        "role": "mfa-exempt-e2e",
        "password": True,
        "rbac": ("dscc_admin", "ALL", None),
    },
    # DEV/TEST ONLY: the Police side of the e2e tests (opens the fitness renewal window, X11)
    {
        "email": "e2e.police@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "E2E Police Administrator",
        "actions": [],
        "role": "mfa-exempt-e2e",
        "password": True,
        "rbac": ("police_admin", "ALL", None),
    },
    {
        "email": "operator@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "DSCC Operator",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("data_entry_operator", "OFFICE", "HQ"),
    },
    {
        "email": "approver.z1@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "Approver Zone 1",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("cro", "OP_ZONE", "Z1"),
    },
    # approval chain users (P3.2), all zones like every role by default (ADR-X91); the inspector
    # and the countersigner belong to the Police organisation since W1.1
    *[
        {
            "email": f"{local}@dscc.local",
            "type": UserType.STAFF,
            "super": False,
            "name": name,
            "actions": ["CONFIGURE_TOTP"],
            "role": None,
            "password": True,
            "rbac": (role, "ALL", None),
        }
        for local, name, role in (
            ("reviewer", "DSCC Officer Reviewer", "officer"),
            ("inspector", "Police Inspector", "police_inspector"),
            ("traffic", "Police Countersigner", "police_countersigner"),
            ("approver", "DSCC CRO", "cro"),
        )
    ],
    {
        "email": "police@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "Police Viewer",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("police_viewer", "ALL", None),
    },
    {
        "email": "police.admin@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "Police Administrator",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("police_admin", "ALL", None),
    },
    {
        "email": "manufacturer.admin@dscc.local",
        "type": UserType.STAFF,
        "super": False,
        "name": "Sample Manufacturer Administrator",
        "actions": ["CONFIGURE_TOTP"],
        "role": None,
        "password": True,
        "rbac": ("manufacturer_admin", "ALL", None),
        "org": "MFR-SAMPLE",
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
    def _organisation(spec: dict[str, Any]) -> Organisation:
        """The organisation of a dev user: its role's kind (police roles belong to the Police
        organisation), a sample manufacturer organisation for the manufacturer admin."""
        if spec["type"] == UserType.CITIZEN:
            return organisation_of_kind(OrganisationKind.CITIZEN)
        if spec.get("org") == "MFR-SAMPLE":
            org, _ = Organisation.objects.get_or_create(
                code="MFR-SAMPLE",
                defaults={
                    "kind": OrganisationKind.MANUFACTURER,
                    "name_bn": "নমুনা প্রস্তুতকারক",
                    "name_en": "Sample Motors",
                },
            )
            return org
        role = Role.objects.filter(code=(spec["rbac"] or ("", ""))[0]).first()
        kind = (
            OrganisationKind.POLICE
            if role and role.organisation_kind == "POLICE"
            else OrganisationKind.DSCC
        )
        return organisation_of_kind(kind)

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

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_dev_users only runs with DJANGO_DEBUG=true.")
        password = settings.DEV_SEED_PASSWORD
        if len(password) < 12:
            raise CommandError("Set DEV_SEED_PASSWORD (at least 12 characters) in .env.")

        for name in ("seed_geo", "seed_permissions", "seed_roles", "seed_offices"):
            call_command(name, stdout=self.stdout)  # roles must exist before they are assigned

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
                    if spec["type"] == UserType.STAFF:
                        keycloak_admin.unmark_citizen(kc_id)
                if spec["type"] == UserType.CITIZEN:
                    keycloak_admin.mark_citizen(kc_id)
                if spec["role"]:
                    keycloak_admin.assign_realm_role(kc_id, spec["role"])
            except KeycloakAdminError as exc:
                raise CommandError(f"Keycloak error for {email}: {exc}") from exc

            user, _ = User.objects.get_or_create(
                email=email,
                defaults={
                    "user_type": spec["type"],
                    "full_name_en": spec["name"],
                    "organisation": self._organisation(spec),
                },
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
