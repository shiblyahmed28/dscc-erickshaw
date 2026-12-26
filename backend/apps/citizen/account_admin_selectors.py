"""Citizen accounts for the officer's page (X9.3): the list with its search and filters, and one
selector per tab of the profile (applications, licences and vehicles, payments, cases,
notifications, history).

* Every query starts from ``user_type = CITIZEN``: a staff account never appears.
* "Linked to the account" means what the prompt says: **created by the account's user** or
  **made for the linked person** (a counter application), so a counter-made application shows too,
  with a column "created by: citizen / counter".
* A NID is never read from a query string: the NID search takes a POST body (``search_by_nid``).
* The records on a tab are narrowed to what the officer may see through their own scope, where a
  scope selector exists (applications, vehicles).
"""

from datetime import date
from typing import Any

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.core.models import AuditLog
from apps.core.pii import nid_hash, validate_nid
from apps.enforcement import selectors as enforcement_selectors
from apps.finance import selectors as finance_selectors
from apps.finance.models import Invoice, Payment
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import DriverAssignment, Registration, Vehicle, VehicleOwnership
from apps.iam import contact
from apps.iam.enums import ScopeType, UserType
from apps.iam.models import User
from apps.iam.selectors import effective_access
from apps.licensing.models import Licence
from apps.notify.models import Message, SmsMessage
from apps.person.models import Person
from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import Application

PAGE = "page.citizen_accounts"
SOURCES = ("SIGNUP", "COUNTER")
STATUSES = ("active", "locked", "unverified")


def account_queryset() -> QuerySet[User]:
    """Citizen accounts only, with the linked person."""
    return User.objects.filter(user_type=UserType.CITIZEN).select_related("person")


def counter_made_ids() -> set[str]:
    """The ids of the accounts a counter made (the audit row of their creation)."""
    return set(
        AuditLog.objects.filter(entity="iam.user", after__action="counter_account").values_list(
            "entity_id", flat=True
        )
    )


def source_of(user: User, counter_ids: set[str] | None = None) -> str:
    ids = counter_ids if counter_ids is not None else counter_made_ids()
    return "COUNTER" if str(user.pk) in ids else "SIGNUP"


def _phone_forms(term: str) -> list[str]:
    """The forms a typed mobile can be stored in: ``+8801…`` and ``01…``."""
    try:
        normal = contact.normalise_mobile(term)
    except contact.ContactError:
        return []
    return [normal, contact.local_mobile(normal)] if normal else []


def search(qs: QuerySet[User], term: str) -> QuerySet[User]:
    """Name, mobile, e-mail, username (the mobile or e-mail it is made from), application number,
    registration number or licence number. The NID is **not** searched here (see ``by_nid``)."""
    text = term.strip()
    if not text:
        return qs
    cond = (
        Q(full_name_bn__icontains=text)
        | Q(full_name_en__icontains=text)
        | Q(email__icontains=text)
        | Q(phone__icontains=text.lstrip("+"))
        | Q(person__name_bn__icontains=text)
        | Q(person__name_en__icontains=text)
    )
    for form in _phone_forms(text):
        cond |= Q(phone=form) | Q(person__mobile=form)
    persons_by_application = Application.objects.filter(application_no__icontains=text)
    cond |= Q(person__in=persons_by_application.values("applicant_person")) | Q(
        pk__in=persons_by_application.values("created_by")
    )
    owners = Registration.objects.filter(registration_no__icontains=text).values(
        "vehicle__ownerships__person"
    )
    cond |= Q(person__in=owners)
    holders = Licence.objects.filter(licence_no__icontains=text).values("holder_person")
    cond |= Q(person__in=holders)
    return qs.filter(cond).distinct()


def by_nid(qs: QuerySet[User], nid: str) -> QuerySet[User]:
    """Accounts whose linked person has this NID. Called with a POST body only."""
    digest = nid_hash(validate_nid(nid))
    return qs.filter(person__in=Person.objects.filter(nid_hash=digest).values("pk"))


def filtered(
    qs: QuerySet[User],
    *,
    status: str = "",
    source: str = "",
    created_from: date | None = None,
    created_to: date | None = None,
) -> QuerySet[User]:
    if status == "active":
        qs = qs.filter(is_active=True)
    elif status == "locked":
        qs = qs.filter(is_active=False)
    elif status == "unverified":  # the person link was never checked against the NID copy
        qs = qs.filter(Q(person__isnull=True) | Q(person_link_verified=False))
    if source in SOURCES:
        ids = counter_made_ids()
        qs = qs.filter(pk__in=ids) if source == "COUNTER" else qs.exclude(pk__in=ids)
    if created_from:
        qs = qs.filter(created_at__date__gte=created_from)
    if created_to:
        qs = qs.filter(created_at__date__lte=created_to)
    return qs


# ------------------------------------------------------------------ the tabs


def sees_everything(viewer: User) -> bool:
    """Does the viewer hold ``page.citizen_accounts`` with the whole city as scope? Such an
    administrator sees every record linked to a citizen's account (a draft included): the page is
    about the account, not about one zone. A narrower scope sees only its own records."""
    return any(s.type == ScopeType.ALL for s in effective_access(viewer).scopes_for(PAGE))


def applications(user: User, viewer: User) -> QuerySet[Application]:
    """Every application the account made or that was made for its person, all types, newest
    first (inside the viewer's scope unless they see the whole city)."""
    mine = Q(created_by=user)
    if user.person_id:
        mine |= Q(applicant_person_id=user.person_id)
    base = (
        workflow_selectors.application_queryset()
        if sees_everything(viewer)
        else workflow_selectors.scope_applications(viewer)
    )
    return base.filter(mine).select_related("vehicle", "op_zone").order_by("-created_at")


def application_row(app: Application, user: User) -> dict[str, Any]:
    from apps.workflow.enums import OPEN_TASK_STATUSES
    from apps.workflow.models import ApprovalTask

    task = (
        ApprovalTask.objects.filter(application=app, status__in=OPEN_TASK_STATUSES)
        .select_related("step")
        .order_by("created_at")
        .first()
    )
    made_by_account = app.created_by_id == user.pk
    return {
        "id": str(app.pk),
        "application_no": app.application_no,
        "type": app.type,
        "state": app.state,
        "current_step": task.step.code if task is not None and task.step_id else "",
        "current_step_bn": task.step.name_bn if task is not None and task.step_id else "",
        "current_step_en": task.step.name_en if task is not None and task.step_id else "",
        "created_at": app.created_at,
        "submitted_at": app.submitted_at,
        "created_by": "CITIZEN" if made_by_account else "COUNTER",
        "link": f"/applications/{app.pk}",
    }


def licences(user: User) -> QuerySet[Licence]:
    if not user.person_id:
        return Licence.objects.none()
    return Licence.objects.filter(holder_person_id=user.person_id).order_by("-created_at")


def vehicles(user: User, viewer: User) -> dict[str, QuerySet[Any]]:
    """Vehicles the person owns now and vehicles they drive now, inside the viewer's scope."""
    if not user.person_id:
        empty = Vehicle.objects.none()
        return {"owned": empty, "driven": empty}
    person = user.person
    owned = fleet_selectors.owner_vehicles(person, viewer)
    driven = fleet_selectors.driver_vehicles(person, viewer)
    if sees_everything(viewer):  # the vehicles of this one person, whatever their zone
        owned = Vehicle.objects.filter(
            pk__in=VehicleOwnership.objects.filter(person=person, period__upper_inf=True).values(
                "vehicle"
            )
        )
        driven = Vehicle.objects.filter(
            pk__in=DriverAssignment.objects.filter(
                driver_person=person, period__contains=timezone.localdate()
            ).values("vehicle")
        )
    return {"owned": owned, "driven": driven}


def invoices(user: User, viewer: User) -> QuerySet[Invoice]:
    if not user.person_id:
        return Invoice.objects.none()
    return finance_selectors.payee_scope(
        viewer,
        Invoice.objects.filter(payer_person_id=user.person_id).select_related("payee"),
    ).order_by("-issue_date", "-created_at")


def payments(user: User, viewer: User) -> QuerySet[Payment]:
    if not user.person_id:
        return Payment.objects.none()
    return finance_selectors.payee_scope(
        viewer,
        Payment.objects.filter(payer_person_id=user.person_id).select_related("invoice"),
        lookup="invoice__payee__code",
    ).order_by("-created_at")


def dues(user: User, viewer: User) -> dict[str, Any]:
    if not user.person_id:
        return {"open_invoices": 0, "arrears": "0.00", "overdue": "0.00"}
    return finance_selectors.person_dues(user.person, viewer)


def cases(user: User) -> Any:
    return enforcement_selectors.citizen_cases(user.person_id)


def messages(user: User) -> QuerySet[Message]:
    return Message.objects.filter(recipient_user=user).order_by("-created_at")


def sms_messages(user: User) -> QuerySet[SmsMessage]:
    return SmsMessage.objects.filter(recipient_user=user).order_by("-id")


def history(user: User) -> QuerySet[AuditLog]:
    """Changes to the account, and to the linked person's own record."""
    mine = Q(entity="iam.user", entity_id=str(user.pk))
    if user.person_id:
        mine |= Q(entity="person.person", entity_id=str(user.person_id))
    return AuditLog.objects.filter(mine).select_related("actor_user").order_by("-at", "-id")


def contact_proofs(user: User) -> dict[str, Any]:
    """How the account's contacts were proved: by a one-time code at sign-up or when added, or
    by an officer (who is named). The counter's contact is typed, not proved."""
    rows = list(
        AuditLog.objects.filter(entity="iam.user", entity_id=str(user.pk))
        .select_related("actor_user")
        .order_by("at", "id")
    )
    mobile_by_code = False
    email_by_code = False
    officer: dict[str, Any] | None = None
    for row in rows:
        after = row.after or {}
        action = after.get("action")
        channel = after.get("channel")
        if action in ("citizen_signup", "add_contact"):
            mobile_by_code = mobile_by_code or channel == "SMS"
            email_by_code = email_by_code or channel == "EMAIL"
        if action == "citizen_change_login":
            by = row.actor_user.shown_name if row.actor_user else after.get("verified_by_officer")
            officer = {"at": row.at, "by": by or ""}
            mobile_by_code = False  # the old proof does not carry over to the new number
    return {
        "mobile_verified": bool(user.phone) and (mobile_by_code or officer is not None),
        "email_verified_by_code": email_by_code,
        "verified_by_officer": officer,
    }
