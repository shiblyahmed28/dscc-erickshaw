"""Make sure the named people exist as administrators (role ``admin``, every permission, all zones,
plus the working roles of the approval chain so they can also act on every step).

The list is ``SEED_ADMIN_EMAILS`` (comma separated) or, when unset, the project's default list
below. For each address: a Keycloak user is created when missing (no password: a setup email lets
them choose one and enrol TOTP), the Django staff user is created or linked, and the ``admin``
role with scope ALL is granted. Safe to run again; an existing user keeps what they have and gains
the role. Keycloak being unreachable is reported, not fatal, so the stack can still start: run it
again (``make seed-admins``) once Keycloak is up. No password is read, printed or stored.
"""

import logging
import os
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.core import audit, links
from apps.core.enums import AuditAction
from apps.iam import access, keycloak_admin
from apps.iam.enums import UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Role, User, UserRole

logger = logging.getLogger(__name__)

DEFAULT_ADMIN_EMAILS = ("shiblyahmed28@gmail.com", "sis.sumon@gmail.com")
ROLE = "dscc_admin"
# The approval engine lets only a holder of a step's role act on it (the administrators also act on
# every task, ADR-R-022), so the DSCC administrators also hold the DSCC work roles (scope ALL).
# Police roles cannot be held by a DSCC user (W1.1): the administrators reach those steps through
# the administrator override. Roles that do not exist are skipped.
WORK_ROLES = (
    "verification_officer", "cro", "officer", "data_entry_operator", "finance_officer",
)  # fmt: skip


def emails() -> list[str]:
    raw = os.environ.get("SEED_ADMIN_EMAILS")
    items = raw.split(",") if raw is not None else list(DEFAULT_ADMIN_EMAILS)
    return [e.strip().lower() for e in items if "@" in e]


class Command(BaseCommand):
    help = "Create or update the seeded administrators (idempotent; see the module docstring)."

    def handle(self, *args: Any, **options: Any) -> None:
        for seed in ("seed_permissions", "seed_roles"):
            call_command(seed, stdout=self.stdout)  # the role must exist and hold everything
        roles = [Role.objects.get(code=ROLE)]
        roles += list(Role.objects.filter(code__in=WORK_ROLES))
        for email in emails():
            self._one(email, roles)

    def _keycloak(self, email: str) -> tuple[str | None, bool]:
        """(Keycloak id or None, created now). Never raises: a missing Keycloak is a warning."""
        try:
            found = keycloak_admin.find_user_by_email(email)
            if found is not None:
                if not User.objects.filter(email__iexact=email, user_type=UserType.CITIZEN):
                    keycloak_admin.unmark_citizen(str(found["id"]))  # staff (ADR-W-033)
                return str(found["id"]), False
            kc_id = keycloak_admin.create_user(
                email=email,
                first_name=email.split("@")[0],
                email_verified=True,
                required_actions=["UPDATE_PASSWORD", "CONFIGURE_TOTP"],
            )
            return kc_id, True
        except (KeycloakAdminError, OSError) as exc:
            self.stderr.write(f"warning  {email}: Keycloak not reachable ({exc}); run it again")
            return None, False

    def _setup_email(self, email: str, kc_id: str) -> None:
        try:
            keycloak_admin.execute_actions_email(
                kc_id,
                ["UPDATE_PASSWORD", "CONFIGURE_TOTP"],
                client_id=settings.KEYCLOAK_OFFICER_CLIENT_ID,
                redirect_uri=f"{links.officer_base()}/officer/",
            )
            self.stdout.write(f"emailed  {email}: link to set a password and enrol TOTP")
        except (KeycloakAdminError, OSError) as exc:
            self.stderr.write(
                f"warning  {email}: setup email not sent ({exc}); use 'Forgot password' at sign-in"
            )

    def _one(self, email: str, roles: list[Role]) -> None:
        kc_id, created = self._keycloak(email)
        user, user_created = User.objects.get_or_create(
            email=email, defaults={"user_type": UserType.STAFF, "full_name_en": email.split("@")[0]}
        )
        if user.user_type != UserType.STAFF:
            self.stderr.write(f"skipped  {email}: the account exists as a citizen account")
            return
        if kc_id and not user.keycloak_sub:
            user.keycloak_sub = kc_id
        user.is_staff = True
        user.set_unusable_password() if user_created else None
        user.save()
        granted = False
        for role in roles:
            if not UserRole.objects.filter(user=user, role=role, scope_type="ALL").exists():
                UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
                audit.record(
                    actor=None,
                    action=AuditAction.CREATE,
                    entity="iam.user_role",
                    entity_id=user.pk,
                    after={"email": email, "role": role.code, "scope": "ALL", "via": "seed_admins"},
                    actor_type="SYSTEM",
                )
                granted = True
        access.bump_user_version(user.pk)
        state = "created" if user_created else "exists "
        self.stdout.write(
            f"{state}  {email}: role admin (all zones){' granted' if granted else ''}"
        )
        if created and kc_id:
            self._setup_email(email, kc_id)
