"""Finance reads: what is owed (arrears, person dues) and which invoices a user may see."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, F, Model, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core import pii
from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration
from apps.iam import contact
from apps.iam.models import ScopeType, organisation_kind_of
from apps.iam.selectors import effective_access

from .enums import (
    ONLINE_CHANNELS,
    OPEN_INVOICE_STATUSES,
    PayChannel,
    PayeeCode,
    PaymentStatus,
)
from .models import Invoice, Payment

REVENUE_PAGE = "page.revenue"
_ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=14, decimal_places=2))


def invoice_queryset() -> QuerySet[Invoice]:
    return Invoice.objects.select_related(
        "payer_person", "registration", "registration__vehicle", "application", "mushak", "payee"
    ).prefetch_related("lines")


def open_balance(qs: QuerySet[Invoice]) -> Decimal:
    """Sum of (total - paid) over the unpaid and part-paid invoices in ``qs``."""
    row = qs.filter(status__in=OPEN_INVOICE_STATUSES).aggregate(
        owed=Coalesce(Sum(F("total") - F("paid_total")), _ZERO)
    )
    return Decimal(row["owed"])


def arrears(registration: Registration) -> Decimal:
    """What is owed on a registration: its open renewal, fitness and request invoices."""
    return open_balance(Invoice.objects.filter(registration=registration))


def person_dues(person: Any, user: Any) -> dict[str, Any]:
    """Everything a person owes, across their vehicles and applications (payer = the person)."""
    today = timezone.localdate()
    open_qs = payee_scope(
        user, Invoice.objects.filter(payer_person=person, status__in=OPEN_INVOICE_STATUSES)
    )
    return {
        "open_invoices": open_qs.count(),
        "arrears": f"{open_balance(open_qs):.2f}",
        "overdue": f"{open_balance(open_qs.filter(due_date__lt=today)):.2f}",
    }


def payee_scope[M: Model](user: Any, qs: QuerySet[M], lookup: str = "payee__code") -> QuerySet[M]:
    """Users of the Police organisation see only the Government treasury's money (W3.1); nobody
    else is narrowed by this. ``lookup`` is the path to the payee code from the queryset's model."""
    if organisation_kind_of(user) == "POLICE":
        return qs.filter(**{lookup: PayeeCode.GOB_TREASURY})
    return qs


def visible_invoices(user: Any, permission: str = REVENUE_PAGE) -> QuerySet[Invoice]:
    """Invoices a staff user may see through ``page.revenue``: those of vehicles in their scope
    (registration or application); a user with scope ALL also sees manual invoices without one.
    ``permission`` names another right whose scope decides instead: taking money at the counter
    uses the scope of ``payment.record_counter`` (X10.3 audit, rule 3)."""
    qs = invoice_queryset()
    qs = payee_scope(user, qs)
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return qs.none()
    if any(s.type == ScopeType.ALL for s in scopes):
        return qs
    vehicles = fleet_selectors.scope_vehicles(user, permission=permission).values("pk")
    cond = Q(registration__vehicle__in=vehicles) | Q(application__vehicle__in=vehicles)
    # X10.3 audit: an application without a vehicle (a bought form, a draft, every licence
    # application) is in scope by its zone, and an unzoned one is its creator's (the same rule as
    # ``workflow.selectors.scope_applications``), so the counter can take its fee
    zone_ids = [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids]
    if zone_ids:
        cond |= Q(application__op_zone_id__in=zone_ids)
    cond |= Q(application__created_by=user, application__op_zone__isnull=True)
    # X2.3: a police user's scope is a division, which no vehicle scope knows: the invoices of the
    # applications routed to their divisions (the fitness fee) are theirs
    divisions = [i for s in scopes if s.type == ScopeType.POLICE_DIVISION for i in s.ids]
    if divisions:
        cond |= Q(application__police_division_id__in=divisions)
    return qs.filter(cond)


def looks_like_nid(term: str) -> bool:
    digits = pii.normalise_nid(term)
    return digits.isascii() and digits.isdigit() and len(digits) in pii.NID_LENGTHS


def _mobile_of(term: str) -> str | None:
    """The normalised ``+8801XXXXXXXXX`` when ``term`` is a Bangladesh mobile number in any of its
    written forms (``01…``, ``+8801…``, ``8801…``, Bangla digits), else ``None``."""
    try:
        return contact.normalise_mobile(term) or None
    except contact.ContactError:
        return None


def search_invoices(qs: QuerySet[Invoice], term: str) -> QuerySet[Invoice]:
    """Counter search (X2.3): an invoice number, an application number, the payer's name (Bangla
    or English) or the payer's mobile number (all of it in any written form, or seven digits or
    more of it). A full NID is never matched here (``invoices_of_nid_or_mobile`` through POST, so it
    stays out of URLs: a bare 13-digit ``8801…`` has a NID's length, so the view refuses it)."""
    text = term.strip()
    cond = (
        Q(invoice_no__icontains=text)
        | Q(application__application_no__icontains=text)
        | Q(payer_person__name_bn__icontains=text)
        | Q(payer_person__name_en__icontains=text)
    )
    mobile = _mobile_of(text)
    if mobile:
        cond |= Q(payer_person__mobile__contains=contact.local_mobile(mobile))
    else:
        digits = pii.normalise_nid(text)
        if digits.isascii() and digits.isdigit() and len(digits) >= 7:
            cond |= Q(payer_person__mobile__contains=digits[-11:])
    return qs.filter(cond)


def invoices_of_nid_or_mobile(qs: QuerySet[Invoice], term: str) -> QuerySet[Invoice]:
    """For the POST search: the invoices whose payer or whose application's applicant holds this
    NID (matched by the keyed hash), or whose payer has this mobile number. A 13-digit ``8801…``
    is both a possible NID and a mobile, so both are tried; the number is in a body, never a URL.
    Raises ``NID_INVALID_FORMAT`` when ``term`` is neither a NID nor a mobile."""
    mobile = _mobile_of(term)
    try:
        digest: str | None = pii.nid_hash(pii.validate_nid(term))
    except BusinessRuleError:
        if mobile is None:
            raise
        digest = None
    cond = Q(pk__isnull=True)  # matches nothing; widened by what the term can be
    if digest:
        cond |= Q(payer_person__nid_hash=digest) | Q(application__applicant_person__nid_hash=digest)
    if mobile:
        cond |= Q(payer_person__mobile__contains=contact.local_mobile(mobile))
    return qs.filter(cond)


def own_invoices(user: Any) -> QuerySet[Invoice]:
    """A citizen's own invoices (they are the payer)."""
    person_id = getattr(user, "person_id", None)
    if person_id is None:
        return invoice_queryset().none()
    return invoice_queryset().filter(payer_person_id=person_id)


def slip_pending_ids(invoices: Any) -> set[Any]:
    """The invoices whose bank deposit slip waits to be verified: the payer has done their part, so
    no page may ask them to pay again (B-071)."""
    return set(
        Payment.objects.filter(
            invoice__in=invoices, channel=PayChannel.BANK, status=PaymentStatus.PENDING
        ).values_list("invoice_id", flat=True)
    )


def online_pending_ids(invoices: Any) -> set[Any]:
    """The invoices with an online payment the provider has not answered yet: the page says so, or
    the payer pays twice (B-115). They may still pay again: a new attempt settles this one first."""
    return set(
        Payment.objects.filter(
            invoice__in=invoices, channel__in=ONLINE_CHANNELS, status=PaymentStatus.PENDING
        ).values_list("invoice_id", flat=True)
    )


def due_summary(qs: QuerySet[Invoice], today: date | None = None) -> dict[str, Any]:
    day = today or timezone.localdate()
    open_qs = qs.filter(status__in=OPEN_INVOICE_STATUSES)
    overdue = open_qs.filter(due_date__lt=day)
    return {
        "open_count": open_qs.count(),
        "open_total": f"{open_balance(open_qs):.2f}",
        "overdue_count": overdue.count(),
        "overdue_total": f"{open_balance(overdue):.2f}",
    }
