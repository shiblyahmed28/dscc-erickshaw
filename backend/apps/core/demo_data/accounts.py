"""The demo logins: one or two staff per default role, the citizen accounts of the owners, and the
password of each maker's login. Passwords come from ``DEMO_STAFF_PASSWORD`` and are never printed;
unless ``DEMO_KEEP_PASSWORDS`` is on, Keycloak asks for a new one at the first sign-in."""

from typing import Any

from django.conf import settings

from apps.core import audit
from apps.core.demo_data import kit, makers
from apps.core.enums import AuditAction
from apps.core.models import AuditLog
from apps.geo.models import OpZone
from apps.iam import keycloak_admin
from apps.iam.enums import OrganisationKind, UserType
from apps.iam.models import Role, User, organisation_of_kind
from apps.iam.registry import DEFAULT_ROLES
from apps.iam.services import citizen_accounts, users
from apps.iam.services._common import AssignmentInput
from apps.workflow import approvals
from apps.workflow.models import Application

# two people for the busiest roles (the second one in a single zone); one for every other role
TWO_OF = ("officer", "data_entry_operator", "cro", "committee_member")
ZONED = ("officer", "data_entry_operator", "cro")
GIVEN = "demo_login_given"


def staff_email(role: str, number: int = 1) -> str:
    return f"demo.{role.replace('_', '.')}{'' if number == 1 else number}@{kit.EMAIL_DOMAIN}"


def set_password(user: User) -> None:
    keycloak_admin.set_password_unless_used(
        str(user.keycloak_sub),
        settings.DEMO_STAFF_PASSWORD,
        temporary=not settings.DEMO_KEEP_PASSWORDS,
    )


def _organisation(role: Role) -> Any:
    if role.organisation_kind == OrganisationKind.MANUFACTURER:
        company = User.objects.filter(email=makers.login_email(0)).first()
        return company.organisation if company else None
    return organisation_of_kind(OrganisationKind(role.organisation_kind))


def staff(actor: User, codes: tuple[str, ...] | None = None) -> int:
    """The staff of the default roles (or of ``codes`` only). The super admin is the seeded one and
    a company's administrator is the login its licence made."""
    wanted = [
        d.code
        for d in DEFAULT_ROLES
        if d.code not in ("super_admin", "manufacturer_admin")
        and (codes is None or d.code in codes)
    ]
    zones = list(OpZone.objects.order_by("code"))
    made = 0
    for position, code in enumerate(wanted):
        role = Role.objects.filter(code=code, is_active=True).first()
        organisation = _organisation(role) if role else None
        if role is None or organisation is None:
            continue
        for number in (1, 2) if code in TWO_OF else (1,):
            email = staff_email(code, number)
            if User.objects.filter(email__iexact=email).exists():
                continue
            scope = AssignmentInput(role_id=role.pk)
            if number == 2 and code in ZONED and zones:
                scope = AssignmentInput(
                    role_id=role.pk,
                    scope_type="OP_ZONE",
                    scope_ids=[str(zones[position % len(zones)].pk)],
                )
            who = kit.identity(5000 + position * 2 + number)
            result = users.create_staff_user(
                actor=actor,
                email=email,
                full_name_bn=who.name_bn,
                full_name_en=who.name_en,
                organisation_id=organisation.pk,
                roles=[scope],
                temporary_password=settings.DEMO_STAFF_PASSWORD,
            )
            if settings.DEMO_KEEP_PASSWORDS:
                set_password(result.user)
            made += 1
    return made


def maker_login(index: int) -> None:
    """The login the licence made: give it the demo password."""
    user = User.objects.filter(email=makers.login_email(index)).first()
    if user is not None and user.keycloak_sub:
        set_password(user)


def citizens(actor: User, counts: kit.Counts) -> int:
    """An account for every demo owner (sign in with the mobile number), with the NID link
    verified as an officer does after seeing the NID copy. Filing a counter application already
    makes the account (a task), so an existing one still needs the password; the audit row says
    it has been given, and a second run leaves it alone."""
    made = 0
    for i in range(counts.owners):
        person = kit.person(actor, kit.OWNERS + i, as_owner=True)
        citizen_accounts.ensure_counter_account(actor=actor, person=person)
        account = User.objects.filter(person=person, user_type=UserType.CITIZEN).first()
        if account is None or not account.keycloak_sub or _given(account):
            continue
        set_password(account)
        application = Application.objects.filter(applicant_person=person).first()
        if application is not None:
            approvals.verify_citizen_link(actor=actor, application=application)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=account.pk,
            after={"action": GIVEN},
        )
        made += 1
    return made


def _given(account: User) -> bool:
    return AuditLog.objects.filter(
        entity="iam.user", entity_id=str(account.pk), after__action=GIVEN
    ).exists()
