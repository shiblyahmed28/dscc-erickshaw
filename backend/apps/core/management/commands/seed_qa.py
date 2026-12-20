"""X18: the QA seed, on top of ``seed_demo``. QA stack only (``QA_STACK``, set by
``docker-compose.qa.yml``); safe to run again. It adds what the access and workflow tests need and
the demonstration set does not make: custom roles, a user with two roles, officers in fixed zones,
a second police pair, a second committee, an expired company licence and a test authenticator for
every staff login. It sends nothing and prints no password or secret.
"""

import json
import os
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.core.demo_data import kit, qa
from apps.geo.models import OpZone
from apps.iam import keycloak_admin
from apps.iam.enums import OrganisationKind, UserType
from apps.iam.models import Role, User, organisation_of_kind
from apps.iam.services import roles as role_services
from apps.iam.services import users
from apps.iam.services._common import AssignmentInput
from apps.licensing import committees
from apps.licensing.models import Committee, Licence

DOMAIN = "qa.example"  # reserved: nothing sent there is delivered
EXEMPT = "e2e.officer@dscc.local"  # signs in without TOTP (realm role mfa-exempt-e2e)

CUSTOM_ROLES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    # code: (name_en, name_bn, permission prefixes of the officer role that it takes)
    "qa_wide": ("QA wide", "কিউএ বিস্তৃত", ("",)),
    "qa_narrow": ("QA narrow", "কিউএ সীমিত", ("page.vehicles", "page.owners")),
}
# local part, name, roles, zone codes (none: all zones)
STAFF: tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("custom.wide", "QA Wide", ("qa_wide",), ()),
    ("custom.narrow", "QA Narrow", ("qa_narrow",), ()),
    ("two.roles", "QA Two Roles", ("officer", "data_entry_operator"), ()),
    ("officer.z1", "QA Officer Zone One", ("officer",), ("Z1",)),
    ("officer.z4", "QA Officer Zone Four", ("officer",), ("Z4",)),
    ("officer.all", "QA Officer All Zones", ("officer",), ()),
    ("inspector2", "QA Police Inspector Two", ("police_inspector",), ()),
    ("countersigner2", "QA Police Countersigner Two", ("police_countersigner",), ()),
)


def email_of(local: str) -> str:
    return f"qa.{local}@{DOMAIN}"


class Command(BaseCommand):
    help = "QA stack only (X18): custom roles, zone officers, TOTP and other test fixtures."

    def handle(self, *args: Any, **options: Any) -> None:
        secret = os.environ.get("QA_TOTP_SECRET", "")
        if os.environ.get("QA_STACK") != "1" or not settings.DEBUG:
            raise CommandError("seed_qa runs on the QA stack only (make qa-seed)")
        if len(secret) < 16 or len(settings.DEMO_STAFF_PASSWORD) < 12:
            raise CommandError("QA_TOTP_SECRET and DEMO_STAFF_PASSWORD must be set in .env.qa")
        actor = (
            User.objects.filter(is_active=True, role_assignments__role__code="super_admin")
            .order_by("email")
            .first()
        )
        if actor is None:
            raise CommandError("no super admin: start the stack first (make qa-up)")
        self._say("custom roles", self._roles(actor))
        self._say("staff users", self._staff(actor))
        with transaction.atomic():
            self._say("committees", self._committee(actor))
        with kit.quiet():
            self._say("chassis", qa.chassis_states(actor))
            self._say("tags", qa.tags(actor))
            self._say("inspection and appointment slots", qa.slots(actor))
            self._say("citizens", qa.citizens(actor))
        self._say("expired company licences", self._expired_licence())
        self._say("authenticators", self._totp(secret))

    def _say(self, name: str, made: int) -> None:
        self.stdout.write(f"seed_qa: {name}: {made} made")

    def _roles(self, actor: User) -> int:
        officer = Role.objects.get(code="officer")
        held = role_services.role_permission_codes(officer)
        made = 0
        for code, (name_en, name_bn, prefixes) in CUSTOM_ROLES.items():
            if Role.objects.filter(code=code).exists():
                continue
            codes = [c for c in held if c.startswith(prefixes)]
            if not codes:
                raise CommandError(f"{code}: the officer role holds none of {prefixes}")
            role_services.create_role(
                actor=actor,
                code=code,
                name_bn=name_bn,
                name_en=name_en,
                permission_codes=codes,
                organisation_kind="DSCC",
            )
            made += 1
        return made

    def _staff(self, actor: User) -> int:
        made = 0
        for local, name, codes, zones in STAFF:
            email = email_of(local)
            if User.objects.filter(email__iexact=email).exists():
                continue
            scope: dict[str, Any] = {}
            if zones:
                ids = [str(OpZone.objects.get(code=z).pk) for z in zones]
                scope = {"scope_type": "OP_ZONE", "scope_ids": ids}
            chosen = list(Role.objects.filter(code__in=codes))
            if len(chosen) != len(codes):
                raise CommandError(f"{email}: a role of {codes} does not exist")
            kind = chosen[0].organisation_kind
            users.create_staff_user(
                actor=actor,
                email=email,
                full_name_bn=name,
                full_name_en=name,
                organisation_id=organisation_of_kind(OrganisationKind(kind)).pk,
                roles=[AssignmentInput(role_id=r.pk, **scope) for r in chosen],
                temporary_password=settings.DEMO_STAFF_PASSWORD,
            )
            made += 1
        return made

    def _committee(self, actor: User) -> int:
        """A second committee (model approvals), seated like the manufacturer one."""
        if Committee.objects.filter(purpose="MODEL", is_active=True).exists():
            return 0
        source = Committee.objects.filter(purpose="MANUFACTURER", is_active=True).first()
        if source is None:
            raise CommandError("no manufacturer committee: run the demo seed first")
        committee = committees.save_committee(
            actor=actor,
            name_bn="কিউএ মডেল অনুমোদন কমিটি",
            name_en="QA Model Approval Committee",
            purpose="MODEL",
            is_active=True,
        )
        for seat in source.memberships.filter(to_at__isnull=True):
            committees.add_member(
                actor=actor, committee=committee, user_id=seat.user_id, role=seat.role
            )
        return 1

    def _expired_licence(self) -> int:
        """The last demonstration company's licence ran out last week. No service shortens a
        validity, so the dates are written directly (test data only)."""
        yesterweek = timezone.localdate() - timedelta(days=7)
        rows = Licence.objects.filter(kind="MANUFACTURER").exclude(licence_no__startswith="SAMPLE")
        rows = rows.order_by("licence_no")
        last = rows.last()
        if last is None or (rows.filter(valid_until__lt=timezone.localdate()).exists()):
            return 0
        Licence.objects.filter(pk=last.pk).update(
            valid_from=yesterweek - timedelta(days=365), valid_until=yesterweek
        )
        if last.organisation_id:
            from apps.fleet.models import Manufacturer

            Manufacturer.objects.filter(organisation_id=last.organisation_id).update(
                licence_valid_to=yesterweek
            )
        return 1

    def _totp(self, secret: str) -> int:
        """Give every staff login but the exempt one the test authenticator, so that a browser
        test can compute the code. Passwords are made permanent."""
        made = 0
        staff = User.objects.filter(user_type=UserType.STAFF, is_active=True).exclude(email=EXEMPT)
        for user in staff.exclude(keycloak_sub__isnull=True).exclude(keycloak_sub=""):
            sub = str(user.keycloak_sub)
            creds = keycloak_admin._request("GET", f"/users/{sub}/credentials").json()
            if any(c.get("type") == "otp" for c in creds):
                continue
            domain = user.email.rsplit("@", 1)[-1]
            if domain in (DOMAIN, kit.EMAIL_DOMAIN):
                # refused as "used before" when it is the password already; that is fine
                keycloak_admin.set_password_unless_used(
                    sub, settings.DEMO_STAFF_PASSWORD, temporary=False
                )
            otp = {
                "type": "otp",
                "userLabel": "qa",
                "secretData": json.dumps({"value": secret}),
                "credentialData": json.dumps(
                    {
                        "subType": "totp",
                        "digits": 6,
                        "period": 30,
                        "counter": 0,
                        "algorithm": "HmacSHA1",
                    }
                ),
            }
            keycloak_admin._request(
                "PUT", f"/users/{sub}", json={"credentials": [otp], "requiredActions": []}
            )
            made += 1
        return made
