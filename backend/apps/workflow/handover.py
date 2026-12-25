"""The handover of a new registration's documents at the DSCC desk (W7.2, REVISION_W §2 step 12).

An officer with ``registration.handover`` starts it; a one-time code goes to the owner's email or
mobile (the officer chooses); the owner tells the code; the officer ticks what was handed over
(plate, card, Blue Book, others) and verifies. The code is the ``HANDOVER`` purpose of ``iam_otp``,
so the resend and attempt limits are those of every code (W2.1). The result is a
``fleet_document_handover`` row (the log) and the application's COLLECTION step finishes:
COLLECTED. Nothing is deleted; a wrong code only counts.
"""

from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet.enums import (
    DocumentPrintType,
    HandoverItem,
    HandoverStatus,
    RegistrationStatus,
)
from apps.fleet.models import DocumentHandover, Registration
from apps.iam import contact, otp
from apps.iam.enums import OtpChannel, OtpPurpose

from . import engine
from .enums import ApplicationState, ApplicationType, EventType
from .models import Application


def application_of(registration: Registration) -> Application | None:
    if not registration.application_id:
        return None
    return Application.objects.filter(pk=registration.application_id).first()


#: The requests that end with one thing to collect (the walk of W17, B-073: before, no desk could
#: hand it over and the request stayed "ready for collection" for ever).
REQUEST_ITEMS = {
    ApplicationType.DUPLICATE_PLATE: HandoverItem.PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK: HandoverItem.BLUE_BOOK,
}

#: What a new registration's owner is to receive (X18, the human 2026-12-22: a collection with only
#: the Blue Book is allowed and is marked partly collected until the rest is handed over too).
REQUIRED_ITEMS = (HandoverItem.PLATE, HandoverItem.CARD, HandoverItem.BLUE_BOOK)


def delivered_items(registration: Registration) -> set[str]:
    """Every item of every delivered handover of this registration."""
    out: set[str] = set()
    for items in registration.handovers.filter(status=HandoverStatus.DELIVERED).values_list(
        "items", flat=True
    ):
        out |= set(items)
    return out


def collection(registration: Registration) -> dict[str, Any]:
    """``NONE`` (nothing handed over), ``PARTIAL`` (something is still to be collected) or
    ``COMPLETE``, with the items still to collect."""
    done = delivered_items(registration)
    missing = [i for i in REQUIRED_ITEMS if i not in done]
    state = "NONE"
    if registration.handovers.filter(status=HandoverStatus.DELIVERED).exists():
        state = "PARTIAL" if missing else "COMPLETE"
    return {"state": state, "missing": missing, "delivered_items": sorted(done)}


def request_to_collect(registration: Registration) -> Application | None:
    """The oldest duplicate plate or Blue Book of this registration that waits at the desk. The
    papers of the registration itself go first: while something of those can still be handed
    over, that is the open collection."""
    first = application_of(registration)
    if first is not None:
        if first.state == ApplicationState.READY_FOR_COLLECTION:
            return None
        coll = collection(registration)
        if coll["state"] == "PARTIAL" and any(
            i not in coll["delivered_items"] for i in available_items(registration)
        ):
            return None
    return (
        Application.objects.filter(
            registration_id=str(registration.pk),
            type__in=list(REQUEST_ITEMS),
            state=ApplicationState.READY_FOR_COLLECTION,
        )
        .order_by("created_at")
        .first()
    )


def request_items(app: Application, registration: Registration) -> list[str]:
    """The thing the request is for, when it exists: the new Blue Book, or a plate printed since
    the request was approved (the plate that was lost does not count)."""
    item = REQUEST_ITEMS[ApplicationType(app.type)]
    if item == HandoverItem.BLUE_BOOK:
        return [item]
    approved = app.events.filter(event=EventType.ISSUED).order_by("-at").first()
    prints = registration.document_prints.filter(doc_type=DocumentPrintType.PLATE)
    if approved is not None:
        prints = prints.filter(printed_at__gte=approved.at)
    return [item] if prints.exists() else []


def available_items(registration: Registration) -> list[str]:
    """What exists to hand over: a printed plate, a printed card, the Blue Book."""
    out: list[str] = []
    prints = set(registration.document_prints.values_list("doc_type", flat=True))
    if DocumentPrintType.PLATE in prints:
        out.append(HandoverItem.PLATE)
    if DocumentPrintType.CARD in prints:
        out.append(HandoverItem.CARD)
    if registration.blue_books.filter(superseded_by__isnull=True).exists():
        out.append(HandoverItem.BLUE_BOOK)
    return out


def contact_for(registration: Registration, channel: str) -> str:
    """The owner's email or mobile, normalised (empty when none is recorded)."""
    person = registration.owner_person
    try:
        if channel == OtpChannel.EMAIL and person.email:
            return contact.normalise_email(person.email)
        if channel == OtpChannel.SMS and person.mobile:
            return contact.normalise_mobile(person.mobile)
    except contact.ContactError:
        return ""
    return ""


def _hints(registration: Registration) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for channel in (OtpChannel.EMAIL, OtpChannel.SMS):
        target = contact_for(registration, channel)
        out[channel] = target or None
    return out


def _describe(row: DocumentHandover | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": str(row.pk),
        "status": row.status,
        "channel": row.channel,
        "target_hint": row.target_hint,
        "started_at": row.started_at,
        "started_by": row.started_by.full_name_en or row.started_by.email,
        "started_by_bn": row.started_by.full_name_bn or row.started_by.full_name_en,
        "resend_count": row.resend_count,
        "wrong_tries": row.wrong_tries,
        "items": row.items,
        "other_items": row.other_items,
        "delivered_at": row.delivered_at,
        "delivered_by": (row.delivered_by.full_name_en or row.delivered_by.email)
        if row.delivered_by
        else "",
        "delivered_by_bn": (row.delivered_by.full_name_bn or row.delivered_by.full_name_en)
        if row.delivered_by
        else "",
    }


def status(registration: Registration) -> dict[str, Any]:
    """What the handover screen shows: can it start, the contacts (in full), the items that exist,
    the current handover and the log of earlier ones."""
    app = application_of(registration)
    rows = list(registration.handovers.select_related("started_by", "delivered_by"))
    delivered = next((r for r in rows if r.status == HandoverStatus.DELIVERED), None)
    current = next((r for r in rows if r.status == HandoverStatus.STARTED), None)
    ready = (
        app is not None
        and app.state == ApplicationState.READY_FOR_COLLECTION
        and registration.status == RegistrationStatus.ACTIVE
    )
    wanted = request_to_collect(registration)
    if wanted is not None:
        items = request_items(wanted, registration)
        live = registration.status == RegistrationStatus.ACTIVE
        return {
            "ready": live and bool(items),
            "can_start": live and bool(items) and current is None,
            "delivered": False,
            "collection": {
                "state": "NONE",
                "missing": [REQUEST_ITEMS[ApplicationType(wanted.type)]],
                "delivered_items": [],
            },
            "contacts": _hints(registration),
            "items_available": items,
            "application_id": str(wanted.pk),
            "application_no": wanted.application_no,
            "current": _describe(current),
            "log": [_describe(r) for r in rows],
        }
    coll = collection(registration)
    remaining = [i for i in available_items(registration) if i not in coll["delivered_items"]]
    more = (
        coll["state"] == "PARTIAL"
        and app is not None
        and app.state == ApplicationState.COLLECTED
        and registration.status == RegistrationStatus.ACTIVE
        and bool(remaining)
    )
    return {
        "ready": ready or more,
        "can_start": (ready and current is None and delivered is None)
        or (more and current is None),
        "delivered": delivered is not None,
        "collection": coll,
        "contacts": _hints(registration),
        "items_available": remaining
        if coll["state"] == "PARTIAL"
        else available_items(registration),
        "application_id": str(app.pk) if app else None,
        "application_no": app.application_no if app else "",
        "current": _describe(current),
        "log": [_describe(r) for r in rows],
    }


def _ready(registration: Registration) -> Application:
    """Ready for the first handover, or (state COLLECTED) for a later one while the collection is
    only partial."""
    app = application_of(registration)
    if app is None or registration.status != RegistrationStatus.ACTIVE:
        raise BusinessRuleError.from_code("HANDOVER_NOT_READY")
    wanted = request_to_collect(registration)
    if wanted is not None:
        if request_items(wanted, registration):
            return wanted
        raise BusinessRuleError.from_code("HANDOVER_NOT_READY")  # its plate is not printed yet
    if app.state == ApplicationState.READY_FOR_COLLECTION:
        return app
    if app.state == ApplicationState.COLLECTED and collection(registration)["state"] == "PARTIAL":
        done = delivered_items(registration)
        if any(i not in done for i in available_items(registration)):
            return app  # something printed is still to be collected
    raise BusinessRuleError.from_code("HANDOVER_NOT_READY")


def start(
    *, actor: Any, registration: Registration, channel: str, request: Any = None
) -> DocumentHandover:
    """Send the code to the owner and open the handover."""
    if channel not in OtpChannel.values:
        raise BusinessRuleError.from_code("validation")
    ip = getattr(request, "META", {}).get("REMOTE_ADDR") if request is not None else None
    with transaction.atomic():
        reg = (
            Registration.objects.select_for_update()
            .select_related("owner_person")
            .get(pk=registration.pk)
        )
        if collection(reg)["state"] == "COMPLETE" and request_to_collect(reg) is None:
            raise BusinessRuleError.from_code("HANDOVER_DONE")
        app = _ready(reg)
        if reg.handovers.filter(status=HandoverStatus.STARTED).exists():
            raise BusinessRuleError.from_code("HANDOVER_STARTED")
        target = contact_for(reg, channel)
        if not target:
            raise BusinessRuleError.from_code("HANDOVER_NO_CONTACT")
        from apps.tags import plates  # X13.3: lazy, the tags app sits above workflow

        if app.type != ApplicationType.DUPLICATE_BLUE_BOOK:  # a book alone has no tags
            plates.on_handover_start(actor=actor, registration=reg)  # drawn now, if so set
        code = otp.issue(purpose=OtpPurpose.HANDOVER, channel=channel, target=target, ip=ip)
        row = DocumentHandover(
            registration=reg,
            application_id=app.pk,
            channel=channel,
            target_hint=code.target_hint,
            otp=code,
            started_by=actor,
        )
        row.stamp(actor)
        row.save()
        _audit(actor, row, AuditAction.CREATE, None, {"channel": channel}, request)
    return row


def resend(*, actor: Any, handover: DocumentHandover, request: Any = None) -> DocumentHandover:
    """A new code to the same contact (the limits of every code apply)."""
    ip = getattr(request, "META", {}).get("REMOTE_ADDR") if request is not None else None
    with transaction.atomic():
        row = (
            DocumentHandover.objects.select_for_update()
            .select_related("registration__owner_person")
            .get(pk=handover.pk)
        )
        if row.status != HandoverStatus.STARTED:
            raise BusinessRuleError.from_code("HANDOVER_NOT_OPEN")
        target = contact_for(row.registration, row.channel)
        if not target:
            raise BusinessRuleError.from_code("HANDOVER_NO_CONTACT")
        row.otp = otp.issue(purpose=OtpPurpose.HANDOVER, channel=row.channel, target=target, ip=ip)
        row.resend_count = F("resend_count") + 1
        row.stamp(actor)
        row.save()
        row.refresh_from_db()
        _audit(actor, row, AuditAction.UPDATE, None, {"resend": row.resend_count}, request)
    return row


def verify(
    *,
    actor: Any,
    handover: DocumentHandover,
    code: str,
    items: list[str],
    other_items: str = "",
    request: Any = None,
) -> DocumentHandover:
    """The owner told the code: check it, record what was handed over and finish the collection.
    A wrong code is counted in the handover (and in the code's own tries) and changes nothing."""
    chosen = sorted(set(items))
    row = DocumentHandover.objects.select_related("registration__owner_person").get(pk=handover.pk)
    if row.status != HandoverStatus.STARTED:
        raise BusinessRuleError.from_code("HANDOVER_NOT_OPEN")
    app = Application.objects.get(pk=str(row.application_id))
    if app.type in REQUEST_ITEMS:
        allowed = request_items(app, row.registration)
    else:
        done = delivered_items(row.registration)
        allowed = [i for i in available_items(row.registration) if i not in done]
    if (not chosen and not other_items.strip()) or any(i not in allowed for i in chosen):
        raise BusinessRuleError.from_code("HANDOVER_ITEMS_INVALID")
    if row.wrong_tries >= settings.OTP_MAX_ATTEMPTS:
        raise BusinessRuleError.from_code("HANDOVER_LOCKED")
    from apps.tags import plates  # X13.3: lazy, the tags app sits above workflow

    if app.type != ApplicationType.DUPLICATE_BLUE_BOOK:
        plates.gate(row.registration)  # a smart plate's three-way check comes before the code
    try:
        # this handover's own code: another code of the same owner is never touched or burnt
        otp.verify_id(otp_id=str(row.otp_id), purpose=OtpPurpose.HANDOVER, code=code)
    except BusinessRuleError:
        DocumentHandover.objects.filter(pk=row.pk).update(wrong_tries=F("wrong_tries") + 1)
        row.refresh_from_db()
        _audit(actor, row, AuditAction.UPDATE, None, {"wrong_code": True}, request)
        if row.wrong_tries >= settings.OTP_MAX_ATTEMPTS:
            # too many wrong codes in one handover (new codes included): it is closed, and the
            # officer starts a fresh one (the usual code limits apply)
            cancel(
                actor=actor, handover=row, reason="Locked: too many wrong codes", request=request
            )
            raise BusinessRuleError.from_code("HANDOVER_LOCKED") from None
        raise
    with transaction.atomic():
        locked = (
            DocumentHandover.objects.select_for_update()
            .select_related("registration")
            .get(pk=row.pk)
        )
        if locked.status != HandoverStatus.STARTED:
            raise BusinessRuleError.from_code("HANDOVER_NOT_OPEN")
        locked.status = HandoverStatus.DELIVERED
        locked.items = chosen
        locked.other_items = other_items.strip()[:300]
        locked.delivered_by = actor
        locked.delivered_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        app = Application.objects.select_for_update().get(pk=str(locked.application_id))
        if app.state == ApplicationState.READY_FOR_COLLECTION:  # a later handover finds it done
            engine.complete_collection(app=app, actor=actor)
        _audit(
            actor,
            locked,
            AuditAction.UPDATE,
            {"status": HandoverStatus.STARTED},
            {"items": chosen, "other_items": locked.other_items, "channel": locked.channel},
            request,
        )
        events.emit(
            "registration.handed_over",
            payload={"application_id": app.pk, "registration_id": locked.registration_id},
            actor=actor,
        )
    return locked


def cancel(
    *, actor: Any, handover: DocumentHandover, reason: str, request: Any = None
) -> DocumentHandover:
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        row = DocumentHandover.objects.select_for_update().get(pk=handover.pk)
        if row.status != HandoverStatus.STARTED:
            raise BusinessRuleError.from_code("HANDOVER_NOT_OPEN")
        row.status = HandoverStatus.CANCELLED
        row.cancel_reason = reason.strip()[:300]
        row.stamp(actor)
        row.save()
        _audit(
            actor,
            row,
            AuditAction.UPDATE,
            {"status": HandoverStatus.STARTED},
            {"status": HandoverStatus.CANCELLED, "reason": row.cancel_reason},
            request,
        )
    return row


def complete_simulated(*, registration: Registration, actor: Any) -> DocumentHandover:
    """Development tooling only (``make simulate-application``, tests): record a delivered
    handover without a code, so a scripted run reaches COLLECTED. Never reachable from the API."""
    app = _ready(registration)
    with transaction.atomic():
        row = DocumentHandover(
            registration=registration,
            application_id=app.pk,
            status=HandoverStatus.DELIVERED,
            channel=OtpChannel.SMS,
            target_hint="simulated",
            started_by=actor,
            items=available_items(registration),
            delivered_by=actor,
            delivered_at=timezone.now(),
        )
        row.stamp(actor)
        row.save()
        engine.complete_collection(
            app=Application.objects.select_for_update().get(pk=app.pk), actor=actor
        )
        _audit(actor, row, AuditAction.CREATE, None, {"simulated": True}, None)
    return row


def delivered(app: Application) -> bool:
    """Gate ``HANDED_OVER``: the documents of this application's registration were handed over."""
    return bool(
        app.registration_id
        and DocumentHandover.objects.filter(
            registration_id=app.registration_id, status=HandoverStatus.DELIVERED
        ).exists()
    )


def _audit(
    actor: Any,
    row: DocumentHandover,
    action: str,
    before: dict[str, Any] | None,
    after: dict[str, Any],
    request: Any,
) -> None:
    audit.record(
        actor=actor,
        action=action,
        entity="fleet.document_handover",
        entity_id=row.pk,
        before=before,
        after={
            "registration_id": str(row.registration_id),
            "status": row.status,
            "contact": row.target_hint,
            **after,
        },
        request=request,
    )
