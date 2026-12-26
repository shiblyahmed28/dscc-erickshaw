"""Who a rule's audience means for one event. Every resolver returns recipients with the address
and language they should be written to; nobody is returned twice. A person without a login gets
email only when ``person.email`` is set, and Bangla (the default language)."""

import logging
from dataclasses import dataclass, replace
from typing import Any

from apps.core import settings_store
from apps.fleet import selectors as fleet_selectors
from apps.iam.enums import OrganisationKind, UserType
from apps.iam.models import Role, User
from apps.person.models import Person
from apps.workflow import engine

from .catalogue import EventContext

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Recipient:
    user: User | None
    person: Person | None
    lang: str
    email: str
    mobile: str
    name_bn: str
    name_en: str

    @property
    def key(self) -> str:
        return f"user:{self.user.pk}" if self.user else f"person:{self.person.pk}"  # type: ignore[union-attr]

    @property
    def is_staff(self) -> bool:
        return bool(self.user and self.user.user_type == UserType.STAFF)

    @property
    def is_company(self) -> bool:
        """A user of a manufacturer: staff, but with the company's own pages only."""
        org = self.user.organisation if self.user else None
        return bool(org and org.kind == OrganisationKind.MANUFACTURER)


def for_user(user: User) -> Recipient:
    person = getattr(user, "person", None)
    return Recipient(
        user=user,
        person=person,
        lang=user.preferred_language or "bn",
        email=user.email,
        mobile=(person.mobile if person is not None else "") or "",
        name_bn=user.full_name_bn or user.full_name_en or user.email,
        name_en=user.full_name_en or user.full_name_bn or user.email,
    )


def for_account(user: User) -> Recipient:
    """The citizen account itself: its own e-mail (not the placeholder of a mobile-only account) and
    its own mobile, which an officer may have changed since the person's record was made (X9.3)."""
    from apps.iam import contact

    base = for_user(user)
    return Recipient(
        user=user,
        person=base.person,
        lang=base.lang,
        email=user.email if contact.has_real_email(user.email) else "",
        mobile=user.phone or base.mobile,
        name_bn=base.name_bn,
        name_en=base.name_en,
    )


def for_person(person: Person | None) -> Recipient | None:
    """The person's own account when they have one (in-app + their language), else the person."""
    if person is None:
        return None
    user = User.objects.filter(person=person, is_active=True).first()
    if user is not None:
        return for_user(user)
    return Recipient(
        user=None,
        person=person,
        lang="bn",
        email=person.email,
        mobile=person.mobile,
        name_bn=person.name_bn,
        name_en=person.name_en or person.name_bn,
    )


def users_with_role(code: str, zone: Any, division: Any = None) -> list[User]:
    role = Role.objects.filter(code=code, is_active=True).first()
    if role is None:
        return []
    seen: dict[Any, User] = {}
    for a in engine.role_assignments(role):
        if a.user_id not in seen and engine.assignment_covers(a, zone, division):
            seen[a.user_id] = a.user
    return list(seen.values())


def users_holding_role(code: str) -> list[User]:
    """Everyone who holds the role now, whatever its zone scope."""
    role = Role.objects.filter(code=code, is_active=True).first()
    if role is None:
        return []
    seen: dict[Any, User] = {}
    for a in engine.role_assignments(role):
        seen.setdefault(a.user_id, a.user)
    return list(seen.values())


def users_of_organisation(code: str) -> list[User]:
    return list(
        User.objects.filter(organisation__code=code, organisation__is_active=True, is_active=True)
        .select_related("person")
        .order_by("email")
    )


def users_with_permission(code: str, zone: Any) -> list[User]:
    seen: dict[Any, User] = {}
    for role in Role.objects.filter(is_active=True, role_permissions__permission__code=code):
        for user in users_with_role(role.code, zone):
            seen.setdefault(user.pk, user)
    return list(seen.values())


def _task_assignees(ctx: EventContext) -> list[User]:
    task = ctx.task
    if task is None:
        return []
    if task.assignee_user_id:
        return [task.assignee_user] if task.assignee_user else []
    users = engine.eligible_users(task.step.role, ctx.zone, _division_of(ctx))
    return [u for u in users if u.pk != task.excluded_user_id]


def _company_applicants(ctx: EventContext) -> list[User]:
    """An application of the manufacturer portal is made by the company's administrators, not by
    the person who holds the licence: they are told as well (B-099)."""
    if ctx.application is None or ctx.applicant is None:  # a message without an applicant
        return []
    form = ctx.application.form_data or {}
    organisation_id = (form.get("licence") or {}).get("organisation_id")
    if not organisation_id:
        return []
    return [
        u
        for u in users_with_permission("manufacturer.apply", None)
        if str(u.organisation_id) == str(organisation_id)
    ]


def _division_of(ctx: EventContext) -> Any:
    """The police division the event's application is routed to (None when not routed); for an
    event with no application (a reader's watch hit, X13.5) the division its values name."""
    if ctx.application is not None:
        return ctx.application.police_division_id
    return ctx.values.get("police_division_id") or None


def _watch_duty(ctx: EventContext) -> list[User]:
    """The duty officers of the area (X13.5): the holders of the roles in ``WATCH_DUTY_ROLES``
    whose area covers the event, and only when the event's reason is one the setting texts for."""
    if not ctx.values.get("sms"):
        return []
    out: dict[Any, User] = {}
    for code in settings_store.get_value("WATCH_DUTY_ROLES") or []:
        for user in users_with_role(str(code), ctx.zone, _division_of(ctx)):
            out.setdefault(user.pk, user)
    return list(out.values())


def _tag_alert(ctx: EventContext) -> list[User]:
    """Who is told of a cloned, tampered or foreign tag: the holders (in any zone) of the roles
    in the setting ``TAG_ALERT_ROLES`` (an administrator changes it, rule 21)."""
    out: dict[Any, User] = {}
    for code in settings_store.get_value("TAG_ALERT_ROLES") or []:
        for user in users_holding_role(str(code)):
            out.setdefault(user.pk, user)
    return list(out.values())


def _division_staff(ctx: EventContext) -> list[User]:
    """The booking's assignee when it has one, else everyone who handles that division."""
    from apps.police import selectors as police_selectors

    assignee = str(ctx.values.get("assigned_to_id") or "")
    if assignee:
        user = User.objects.filter(pk=assignee, is_active=True).first()
        return [user] if user else []
    division = str(ctx.values.get("division_id") or "")
    return police_selectors.division_staff(division) if division else []


def resolve(audience: str, ctx: EventContext) -> list[Recipient]:
    out: list[Recipient | None] = []
    if audience == "APPLICANT":
        out = [for_person(ctx.applicant), *(for_user(u) for u in _company_applicants(ctx))]
    elif audience == "OWNER":
        out = [for_person(ctx.owner)]
    elif audience == "NEW_OWNER":
        out = [for_person(ctx.new_owner)]
    elif audience == "VEHICLE_OWNER":  # X4.1: empty unless somebody else pays the fine
        out = [for_person(ctx.vehicle_owner)]
    elif audience == "INVOLVED_DRIVER":  # X4.2: empty unless the event names a driver
        out = [for_person(ctx.driver)]
    elif audience == "DRIVERS":
        drivers = fleet_selectors.current_drivers(ctx.vehicle) if ctx.vehicle else []
        out = [for_person(d.driver_person) for d in drivers]
    elif audience == "TASK_ASSIGNEES":
        out = [for_user(u) for u in _task_assignees(ctx)]
    elif audience == "TASK_CLAIMANT":
        claimant = ctx.task.claimed_by if ctx.task else None
        out = [for_user(claimant)] if claimant else []
    elif audience == "ESCALATION_TARGET":
        out = [for_user(ctx.to_user)] if ctx.to_user else []
    elif audience == "EVENT_ORGANISATION":
        code = str(ctx.values.get("organisation_code") or "")
        out = [for_user(u) for u in users_of_organisation(code)] if code else []
    elif audience == "ACCOUNT_HOLDER":  # X9.3: told even when the account was just locked
        out = [for_account(ctx.to_user)] if ctx.to_user else []
    elif audience == "ESCALATION_SOURCE":
        out = [for_user(ctx.from_user)] if ctx.from_user else []
    elif audience == "EVENT_REQUESTER":
        requester_id = str(ctx.values.get("requester_id") or "")
        user = (
            User.objects.filter(pk=requester_id, is_active=True).first() if requester_id else None
        )
        out = [for_user(user)] if user else []
    elif audience == "ASSIGNED_OFFICERS":  # X3.3: an appointment's officers
        ids = [str(i) for i in ctx.values.get("officer_ids") or []]
        out = [for_user(u) for u in User.objects.filter(pk__in=ids, is_active=True)]
    elif audience == "COMMITTEE_MEMBERS":  # X3.4: who sits on the round's committee
        ids = [str(i) for i in ctx.values.get("member_ids") or []]
        out = [for_user(u) for u in User.objects.filter(pk__in=ids, is_active=True)]
    elif audience == "DIVISION_STAFF":  # W6.1: the officers of the booking's police division
        out = [for_user(u) for u in _division_staff(ctx)]
    elif audience == "WATCH_DUTY":  # X13.5: the duty officers of a reader's watch hit
        # a staff member has no person record: their own phone (set on their account) is used
        out = [replace(for_user(u), mobile=u.phone or "") for u in _watch_duty(ctx)]
    elif audience == "TAG_ALERT":  # X13 audit: the roles of the setting TAG_ALERT_ROLES
        out = [for_user(u) for u in _tag_alert(ctx)]
    elif audience.startswith("ZONE_ROLE:"):
        out = [
            for_user(u)
            for u in users_with_role(audience.split(":", 1)[1], ctx.zone, _division_of(ctx))
        ]
    elif audience.startswith("ROLE:"):  # everyone who holds the role, in any zone (W2.2)
        out = [for_user(u) for u in users_holding_role(audience.split(":", 1)[1])]
    elif audience.startswith("ORGANISATION:"):  # every active user of the organisation (W2.2)
        out = [for_user(u) for u in users_of_organisation(audience.split(":", 1)[1])]
    elif audience.startswith("PERMISSION:"):
        out = [for_user(u) for u in users_with_permission(audience.split(":", 1)[1], ctx.zone)]
    elif audience.startswith("USER:"):
        user = User.objects.filter(pk=audience.split(":", 1)[1], is_active=True).first()
        out = [for_user(user)] if user else []
    else:
        logger.warning("unknown notification audience %r", audience)
    seen: set[str] = set()
    unique: list[Recipient] = []
    for r in out:
        if r is not None and r.key not in seen:
            seen.add(r.key)
            unique.append(r)
    return unique
