"""Licence applications on the workflow engine (X3.2).

Fee first: ``create`` makes the application in ``APP_FEE_DUE`` with only the invoice of its
application fee (or, for a renewal, the renewal fee of the licence's kind). Paying it issues the
application number and opens the form (``FORM_OPEN``); before that the form, the documents and the
submit are refused. ``submit`` checks the per-NID limit again and the required documents (a
DSCC setting per type), then copies the type's policy onto the application (``engine``). The
chain ends with the SYSTEM action ``ISSUE_LICENCE`` (``licensing.application_issue``), which
creates or renews the licence; the application ends ``ISSUED``.

Module forms (X5 to X7) add their own sections and checks with ``register_form``; a type with no
registered form keeps any section sent as data (``form_data["sections"]``).

X6.1: the driving licence application is the one exception to fee-first. It has no application
fee here, so its form opens at once; the learner fee (``DL_LEARNER``) is invoiced by the chain's
payment stage after the submit.
"""

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, photos
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import blocks, engine, required_documents, transitions
from .enums import (
    LICENCE_OPEN_STATES,
    LICENCE_TYPES,
    RETIRED_TYPES,
    ApplicationState,
    ApplicationType,
    Channel,
    DocStatus,
    EventType,
    Flag,
)
from .models import Application, ApplicationDocument

logger = logging.getLogger(__name__)
S = ApplicationState
T = ApplicationType

# the fee paid before the form opens (REVISION_X §5)
APP_FEE: dict[str, str] = {
    T.MANUFACTURER_LICENCE: "MFR_APP",
    T.MODEL_APPROVAL: "MODEL_APP",
    T.GARAGE_LICENCE: "GAR_APP",
}
# X6.1: the driving licence application is the one exception to fee-first. Its learner fee
# (``DL_LEARNER``) is paid after the submit, by the chain's payment stage, so the form opens at
# once (the prompt's Decisions table). ``DL_LIC`` (the driving licence fee) is X6.3's business.
# a renewal pays the renewal fee of the licence's kind first (no licence fee after)
RENEW_FEE: dict[str, str] = {
    "MANUFACTURER": "MFR_RENEW",
    "DRIVING": "DL_RENEW",
    "GARAGE": "GAR_RENEW",
    "CHARGING": "CHG_RENEW",
}
# the fee paid after approval, before the licence is issued (none for a model or a renewal)
LICENCE_FEE: dict[str, str] = {
    T.MANUFACTURER_LICENCE: "MFR_LIC",
    T.GARAGE_LICENCE: "GAR_LIC",
}
# the licence kind each type issues (X3.1); X6.1: the driving application issues the LEARNER
# permit (X6.2 adds the exam, X6.3 the driving licence)
LICENCE_KIND: dict[str, str] = {
    T.MANUFACTURER_LICENCE: "MANUFACTURER",
    T.MODEL_APPROVAL: "MODEL",
    T.DRIVING_LICENCE: "LEARNER",
    T.GARAGE_LICENCE: "GARAGE",
}
# the per-NID limit each type is counted against (X2.6); models and renewals are not
NID_KIND: dict[str, str] = {
    T.MANUFACTURER_LICENCE: "MANUFACTURER",
    T.DRIVING_LICENCE: "DRIVING",
    T.GARAGE_LICENCE: "GARAGE",
}
EDITABLE = (S.FORM_OPEN, S.RETURNED)
MAX_FORM_BYTES = 64 * 1024  # a module form is data, not files


@dataclass(frozen=True)
class ModuleForm:
    """What the module that owns a type's form does with it (X5.1). Both get the application."""

    # the sections of one save, ready to store
    clean: Callable[[dict[str, Any], Any], dict[str, Any]]
    check: Callable[[dict[str, Any], Any], None]  # all stored sections, at submit and resubmit
    # the applicant may start this type at all (XR-2: the driving age at create, not only at
    # the submit, so an under-age application never holds a per-NID place)
    eligible: Callable[[Any], None] | None = None
    # what the module does once the application is submitted (same transaction): ``(app, actor)``
    on_submit: Callable[[Application, Any], None] | None = None


_forms: dict[str, ModuleForm] = {}


def register_form(
    application_type: str,
    *,
    clean: Callable[[dict[str, Any], Any], dict[str, Any]],
    check: Callable[[dict[str, Any], Any], None],
    eligible: Callable[[Any], None] | None = None,
    on_submit: Callable[[Application, Any], None] | None = None,
) -> None:
    """A module higher up says how its form is checked (in its ``AppConfig.ready``)."""
    _forms[str(application_type)] = ModuleForm(clean, check, eligible, on_submit)


def _check_form(app: Application) -> None:
    form = _forms.get(app.type)
    if form is not None:
        form.check((app.form_data or {}).get("sections") or {}, app)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _is_citizen(actor: Any) -> bool:
    return getattr(actor, "user_type", "") == "CITIZEN"


def _lapsed(licence: Any) -> bool:
    """Not counted by the per-NID limit any more (``selectors.active_licences_counter``): its
    renewal takes a place again."""
    from apps.licensing.enums import LicenceStatus

    held = licence.status in (LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED)
    return not held or (
        licence.valid_until is not None and licence.valid_until < timezone.localdate()
    )


# X7.1: a module whose application takes a place of **more than one** limit kind registers its
# own rule here (the garage application counts against the garage **and/or** the charging limit,
# depending on the ticks). The engine asks the module; a type with no rule keeps the one kind
# of ``NID_KIND``.
_LimitKinds = Callable[[Any], list[str]]
_limit_kinds: dict[str, _LimitKinds] = {}


def register_limit_kinds(application_type: str, kinds: _LimitKinds) -> None:
    """A module says which per-NID limit kinds its application takes a place of. The callback
    gets the application (or the form data) and answers with the kinds, in order."""
    _limit_kinds[str(application_type)] = kinds


def limit_kinds(app_type: str, form_data: Any = None) -> list[str]:
    """The per-NID limit kinds an application takes a place of (one, or more for a module that
    registered its own rule)."""
    rule = _limit_kinds.get(str(app_type))
    if rule is not None:
        return [k for k in rule(form_data) if k]
    kind = limit_kind(app_type, form_data)
    return [kind] if kind else []


def limit_kind(app_type: str, form_data: Any = None) -> str | None:
    """The per-NID limit an application takes a place of: the kind it issues, or, for the renewal
    of a lapsed licence, that licence's kind. A model or a live renewal takes none."""
    if app_type != T.LICENCE_RENEWAL:
        return NID_KIND.get(app_type)
    from apps.licensing.models import Licence

    licence_id = ((form_data or {}).get("licence") or {}).get("renews")
    licence = Licence.objects.filter(pk=licence_id).first() if licence_id else None
    return licence.kind if licence is not None and _lapsed(licence) else None


def _reserve(kind: str | None, person: Any, *, actor: Any, exclude: Any = None) -> list[str]:
    """The per-NID limit of the licence kind (inside the caller's transaction; the person row is
    locked first, AGENTS.md rule 16). A citizen gets the neutral refusal. Returns the warnings
    to keep on the application (a WARN limit, an unreachable hub)."""
    if kind is None or person is None:  # a company whose licence names no person (X5.3)
        return []
    from apps.person.nid_limits import NidLimitService

    result = NidLimitService.reserve(
        person, kind, exclude_application=exclude, citizen=_is_citizen(actor)
    )
    raised = ((Flag.OVER_NID_LIMIT, result.warns), (Flag.HUB_UNAVAILABLE, result.hub_warning))
    return [str(flag) for flag, on in raised if on]


def _reserve_kinds(kinds: list[str], person: Any, *, actor: Any, exclude: Any = None) -> list[str]:
    """The per-NID limit of every kind the application takes a place of (X7.1: the garage
    application may take a place of the garage **and** the charging limit). The first kind that
    blocks refuses; a WARN limit of any kind leaves its warning."""
    raised: list[str] = []
    for kind in kinds:
        raised += _reserve(kind, person, actor=actor, exclude=exclude)
    return raised


def reserve_again(app: Application, *, actor: Any) -> None:
    """An appeal reopens a refused application, which no longer counted: take its place again
    (audit X3). Call it before locking the application row (person first)."""
    _reserve_kinds(
        limit_kinds(app.type, app.form_data),
        app.applicant_person,
        actor=actor,
        exclude=app.pk,
    )


def _with_flags(app: Application, raised: list[str]) -> None:
    app.flags = [*app.flags, *[f for f in raised if f not in app.flags]]


def _renewed_licence(person: Any, licence_id: Any, organisation: Any = None) -> Any:
    """The licence a renewal is for: held by the applicant (or, from the manufacturer portal, by
    the user's company), renewable kind, not cancelled or closed, no other renewal open for it. A
    citizen gets one neutral answer for all of these."""
    from apps.licensing.models import Licence

    held = {"organisation": organisation} if organisation is not None else {"holder_person": person}
    licence = (
        Licence.objects.select_for_update()
        .filter(pk=licence_id, **held)
        .exclude(status__in=("CANCELLED", "CLOSED"))
        .first()
        if licence_id and (organisation is not None or person is not None)
        else None
    )
    if licence is None or licence.kind not in RENEW_FEE:
        raise _err("LICENCE_RENEWAL_INVALID")
    busy = Application.objects.filter(
        type=T.LICENCE_RENEWAL,
        form_data__licence__renews=str(licence.pk),
        state__in=LICENCE_OPEN_STATES,
    ).exists()
    if busy:
        raise _err("LICENCE_RENEWAL_INVALID")
    return licence


def renewal_offer(licence: Any, today: date) -> dict[str, Any]:
    """What the holder's page shows about a renewal (B-074): the open one, or whether one can be
    started. It is offered from the first day of ``LICENCE_REMINDER_DAYS``, when the holder is
    first told, and after the licence has ended; ``_renewed_licence`` still decides."""
    from apps.licensing.enums import FINAL_STATUSES
    from apps.licensing.jobs import reminder_days

    open_app = (
        Application.objects.filter(
            type=T.LICENCE_RENEWAL,
            form_data__licence__renews=str(licence.pk),
            state__in=LICENCE_OPEN_STATES,
        )
        .only("pk", "application_no")
        .first()
    )
    due = (
        licence.kind in RENEW_FEE
        and licence.status not in FINAL_STATUSES
        and licence.valid_until is not None
        and (licence.valid_until - today).days <= max(reminder_days(today), default=0)
    )
    return {
        "can_start": due and open_app is None,
        "application_id": str(open_app.pk) if open_app else None,
        "application_no": (open_app.application_no or "") if open_app else "",
    }


def app_fee_code(app: Application) -> str:
    if app.type == T.LICENCE_RENEWAL:
        return RENEW_FEE.get(str(((app.form_data or {}).get("licence") or {}).get("kind")), "")
    return APP_FEE.get(app.type, "")


def fees_before_issue(app: Application) -> set[str]:
    """The fee codes that must stand when the licence is issued or renewed: the application (or
    renewal) fee and the licence fee of the type. A module's own stage fees (the driving learner
    and licence fees, the garage and charging licence fees) are checked by the module as well."""
    return {code for code in (app_fee_code(app), LICENCE_FEE.get(app.type, "")) if code}


def assert_fees_stand(app: Application) -> None:
    """X10.3 audit (X3.2): a fee of the application that was reversed or refunded after it moved
    the application on stops the issue or the renewal until it is paid again. A cancelled
    invoice is not owed (it was replaced or written off)."""
    codes = fees_before_issue(app)
    if not codes:
        return
    owed = (
        app.invoices.exclude(status__in=("PAID", "CANCELLED"))
        .filter(lines__code__in=codes)
        .exists()
    )
    if owed:
        from apps.core.exceptions import ConflictError

        raise ConflictError.from_code("LICENCE_FEE_NOT_PAID")


def create(
    *,
    actor: Any,
    type: str,
    applicant: Any,
    channel: str = Channel.ONLINE,
    renews: Any = None,
    request: Any = None,
) -> Application:
    """A licence application in APP_FEE_DUE with only its fee invoice. No fee active: the form
    opens at once."""
    if type in RETIRED_TYPES:
        # X6.3: the type is retired for new work; the old applications stay readable
        raise _err("APPLICATION_TYPE_RETIRED", type=str(type))
    if type not in LICENCE_TYPES:
        raise _err("APPLICATION_TYPE_INVALID")
    if applicant is None:
        raise _err("PROFILE_INCOMPLETE")
    from apps.person.models import Person

    with transaction.atomic():
        Person.objects.select_for_update().get(pk=applicant.pk)  # first (AGENTS.md rule 16)
        licence_part: dict[str, Any] = {}
        if type == T.LICENCE_RENEWAL:
            licence = _renewed_licence(applicant, renews)
            if licence.kind == "DRIVING":  # X4.1: an unpaid fine may block the renewal
                blocks.require_clear(actor=actor, channel=channel, licence=licence)
            licence_part = _renewal_part(licence)
        else:
            licence_part = {"kind": LICENCE_KIND[type]}
            form = _forms.get(str(type))
            if form is not None and form.eligible is not None:
                form.eligible(applicant)
        raised = _reserve_kinds(
            limit_kinds(type, {"licence": licence_part}), applicant, actor=actor
        )
        return _start(
            actor=actor,
            type=type,
            applicant=applicant,
            channel=channel,
            licence_part=licence_part,
            flags=raised,
            request=request,
        )


def _renewal_part(licence: Any) -> dict[str, Any]:
    part = {"renews": str(licence.pk), "kind": licence.kind}
    if licence.organisation_id:  # the manufacturer portal finds it by the company (X5.3)
        part["organisation_id"] = str(licence.organisation_id)
    return part


def create_company_renewal(
    *, actor: Any, organisation: Any, licence_id: Any, request: Any = None
) -> Application:
    """The renewal of a company's own licence, started in the manufacturer portal (X5.3). The
    applicant is the person who holds the licence (none for an adopted one)."""
    from apps.licensing.models import Licence
    from apps.person.models import Person

    held = Licence.objects.filter(pk=licence_id, organisation=organisation)
    holder = held.values_list("holder_person_id", flat=True).first()
    with transaction.atomic():
        person = Person.objects.select_for_update().get(pk=holder) if holder else None
        licence = _renewed_licence(person, licence_id, organisation=organisation)
        licence_part = _renewal_part(licence)
        raised = _reserve(
            limit_kind(T.LICENCE_RENEWAL, {"licence": licence_part}), person, actor=actor
        )
        return _start(
            actor=actor,
            type=T.LICENCE_RENEWAL,
            applicant=person,
            channel=Channel.ONLINE,
            licence_part=licence_part,
            flags=raised,
            request=request,
        )


def create_for_company(
    *, actor: Any, type: str, applicant: Any, licence_part: dict[str, Any], request: Any = None
) -> Application:
    """A licence application a company starts for itself (X5.3: a model approval). The caller
    has checked the company and holds the lock on its licence; no per-NID limit counts it."""
    return _start(
        actor=actor,
        type=type,
        applicant=applicant,
        channel=Channel.ONLINE,
        licence_part=licence_part,
        flags=[],
        request=request,
    )


def _start(
    *,
    actor: Any,
    type: str,
    applicant: Any,
    channel: str,
    licence_part: dict[str, Any],
    flags: list[str],
    request: Any,
) -> Application:
    """Save the application and its fee invoice (inside the caller's transaction)."""
    from apps.finance import invoices
    from apps.finance.enums import InvoiceKind

    from .forms import _kind_of
    from .services import record_event

    app = Application(
        application_no="",
        type=type,
        kind=_kind_of(type),
        channel=Channel(channel),
        state=S.APP_FEE_DUE,
        applicant_person=applicant,
        assisted_by=actor if getattr(actor, "pk", None) and channel == Channel.COUNTER else None,
        form_data={"schema_version": 1, "licence": licence_part, "sections": {}},
        flags=flags,
    )
    app.stamp(actor)
    app.save()
    record_event(application=app, event=EventType.CREATED, actor=actor, data={"type": type})
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="workflow.application",
        entity_id=app.pk,
        after={"type": type, "channel": channel, "state": app.state},
        request=request,
    )
    code = app_fee_code(app)
    if code and invoices.billable(code):
        invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.APPLICATION,
            lines=[(code, 1)],
            payer_person=applicant,
            application=app,
        )
    else:  # no fee is active: nothing to wait for
        open_form(app, actor=actor, note="no application fee is due")
    return app


def open_form(app: Application, *, actor: Any, note: str = "") -> Application:
    """The fee is paid (or none is due): the application number is issued and the form opens.
    The caller holds the application row lock. A second call does nothing."""
    from .services import number_for, record_event

    if app.state != S.APP_FEE_DUE:
        return app
    if not app.application_no:
        app.application_no = number_for(app.kind)
        app.stamp(actor if getattr(actor, "pk", None) else None)
        app.save(update_fields=["application_no", "updated_at", "updated_by"])
    transitions.set_state(app, S.FORM_OPEN, actor=actor, note=note)
    record_event(
        application=app,
        event=EventType.FORM_BOUGHT,
        actor=actor if getattr(actor, "pk", None) else None,
        data={"application_no": app.application_no, "fee": app_fee_code(app)},
    )
    return app


def on_invoice_paid(invoice: Any) -> None:
    """Finance paid hook: the application fee of a licence application is paid, so the form
    opens. It runs inside the payment's transaction and must never undo the payment (savepoint;
    a failure is logged with ``application.stage_resume_failed`` and ``retry_open`` does it
    again)."""
    if invoice.status != "PAID" or invoice.application_id is None:
        return
    try:
        with transaction.atomic():
            app = Application.objects.select_for_update().get(pk=invoice.application_id)
            if app.type not in LICENCE_TYPES or app.state != S.APP_FEE_DUE:
                return
            if not invoice.lines.filter(code=app_fee_code(app)).exists():
                return
            open_form(app, actor=None, note=f"paid {invoice.invoice_no}")
    except Exception as exc:
        logger.exception("licence application form not opened for invoice %s", invoice.pk)
        from apps.core import events

        events.emit(
            "application.stage_resume_failed",
            payload={
                "application_id": str(invoice.application_id),
                "invoice_id": str(invoice.pk),
                "code": getattr(exc, "code", type(exc).__name__),
            },
            actor=None,
        )


def retry_open(*, application_id: Any, actor: Any = None) -> Application:
    """Open the form of a licence application whose fee is paid but whose paid hook failed (an
    administrator, or the stalled-payment job). Nothing happens when the fee is not paid."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if app.type not in LICENCE_TYPES or app.state != S.APP_FEE_DUE:
            return app
        code = app_fee_code(app)
        if app.invoices.filter(status="PAID", lines__code=code).exists():
            open_form(app, actor=actor, note="retried after the paid fee")
    return app


def retry_stalled() -> int:
    """Every licence application whose fee is paid but which is still APP_FEE_DUE (the job that
    resumes stalled payments calls it). Returns how many opened."""
    opened = 0
    for pk in (
        Application.objects.filter(
            type__in=LICENCE_TYPES, state=S.APP_FEE_DUE, invoices__status="PAID"
        )
        .values_list("pk", flat=True)
        .distinct()
    ):
        try:
            if retry_open(application_id=pk).state == S.FORM_OPEN:
                opened += 1
        except Exception:
            logger.exception("licence application %s: form not opened on retry", pk)
    return opened


def _editable(app: Application) -> None:
    if app.type not in LICENCE_TYPES:
        raise _err("APPLICATION_TYPE_INVALID")
    if app.state not in EDITABLE:
        # before the fee is paid, or after the submit: the form is closed
        raise _err("LICENCE_FORM_CLOSED")


def _without_sealed(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: _without_sealed(v)
            for k, v in value.items()
            if not str(k).endswith(("nid_sealed", "nid_encrypted"))
        }
    if isinstance(value, list):
        return [_without_sealed(v) for v in value]
    return value


def save_form(
    *, actor: Any, application: Application, sections: dict[str, Any], request: Any = None
) -> Application:
    """Store the module form's sections (data only). Refused unless the form is open."""
    if not isinstance(sections, dict) or not all(isinstance(v, dict) for v in sections.values()):
        raise BusinessRuleError("VALIDATION", "ফরমের তথ্য সঠিক নয়।", "The form data is not valid.")
    if len(json.dumps(sections, ensure_ascii=False).encode()) > MAX_FORM_BYTES:
        raise BusinessRuleError("VALIDATION", "ফরমের তথ্য খুব বড়।", "The form data is too large.")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        _editable(app)
        flags_before = list(app.flags or [])
        # sealed values are written by the server only: a client's own are dropped, or the
        # reader's screen would open whatever ciphertext was sent
        sections = _without_sealed(sections)
        module = _forms.get(app.type)
        if module is not None:
            sections = module.clean(sections, app)
        form = dict(app.form_data or {})
        before = dict(form.get("sections") or {})
        form["sections"] = {**before, **sections}
        app.form_data = form
        app.stamp(actor)
        app.save(update_fields=["form_data", "updated_at", "updated_by"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application_form",
            entity_id=app.pk,
            before={"sections": sorted(before)},
            after={"sections": sorted(form["sections"])},
            request=request,
        )
        # a module's form may raise a warning on the application (the driving age check): the
        # write is audited here, where the actor is known (AGENTS.md §6)
        flags_after = list(app.flags or [])
        if flags_after != flags_before:
            app.save(update_fields=["flags", "updated_at", "updated_by"])
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="workflow.application",
                entity_id=app.pk,
                before={"flags": flags_before},
                after={"flags": flags_after},
                request=request,
            )
    return app


def attach_documents(
    *, actor: Any, application: Application, documents: dict[str, list[Any]], request: Any = None
) -> list[ApplicationDocument]:
    """Add files for the required-document keys of the type. Everyone attaches only files they
    uploaded. A new file for a key does not delete the old one (history is kept)."""
    from apps.core.models import File

    made: list[ApplicationDocument] = []
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        _editable(app)
        for key, file_ids in documents.items():
            wanted = required_documents.by_key(
                app.type,
                key,
                required_documents.kind_of(app),
                required_documents.wants_charging_of(app),
            )
            if wanted is None:
                raise _err("DOCUMENT_KEY_INVALID", key=key)
            for file_id in file_ids or []:
                # one's own uploads only, staff too: an id of somebody else's file would otherwise
                # make it readable to everyone who may open this application
                file = File.objects.filter(pk=file_id, uploaded_by=actor).first()
                if file is None:
                    raise _err("FILE_NOT_FOUND")
                if photos.is_photo_slot(wanted.doc_type, wanted.subtype):
                    photos.prepare(actor=actor, file=file)  # X17
                row = ApplicationDocument(
                    application=app,
                    doc_type=wanted.doc_type,
                    subtype=wanted.subtype,
                    file=file,
                    status=DocStatus.PENDING,
                )
                row.stamp(actor)
                row.save()
                made.append(row)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application_document",
            entity_id=app.pk,
            after={"added": {k: len(v or []) for k, v in documents.items()}},
            request=request,
        )
    return made


def missing_documents(app: Application) -> list[str]:
    """Required keys with no file on the application."""
    missing: list[str] = []
    for doc in required_documents.documents_of(app):
        if not doc.required:
            continue
        have = app.documents.filter(doc_type=doc.doc_type, file__isnull=False).exclude(
            status=DocStatus.REJECTED  # a rejected file must be replaced
        )
        if doc.subtype:
            have = have.filter(subtype=doc.subtype)
        if have.count() < doc.count:
            missing.append(doc.key)
    return missing


def assert_complete(app: Application) -> None:
    """The module's form and the required papers: at the submit and at every resubmission."""
    _check_form(app)
    missing = missing_documents(app)
    if missing:
        raise _err("DOCUMENTS_MISSING", keys=", ".join(missing))


def counter_unsubmitted(*, actor: Any, type: str) -> list[Application]:
    """The operator's own counter applications that are not submitted yet (G-017): the counter
    page lists them, so that leaving the page does not strand one."""
    return list(
        Application.objects.filter(
            type=type,
            channel=Channel.COUNTER,
            state__in=(S.APP_FEE_DUE, S.FORM_OPEN),
            created_by=actor,
        )
        .select_related("applicant_person")
        .order_by("-created_at")[:20]
    )


def submit(*, actor: Any, application: Application, request: Any = None) -> Application:
    """Submit the open form: the per-NID limit again, the required documents, then the policy.
    A returned application goes back to the stage that returned it (``approvals.resubmit``)."""
    from . import approvals
    from .services import record_event

    if application.state == S.RETURNED:
        return approvals.resubmit(actor=actor, application=application, request=request)
    with transaction.atomic():
        raised: list[str] = []
        if application.applicant_person_id:
            raised = _reserve_kinds(
                limit_kinds(application.type, application.form_data),
                application.applicant_person,
                actor=actor,
                exclude=application.pk,
            )
        app = Application.objects.select_for_update().get(pk=application.pk)
        if app.type not in LICENCE_TYPES or app.state != S.FORM_OPEN:
            raise _err("LICENCE_FORM_CLOSED")
        assert_complete(app)
        app.submitted_at = timezone.now()
        _with_flags(app, raised)
        app.stamp(actor)
        app.save(update_fields=["submitted_at", "flags", "updated_at", "updated_by"])
        record_event(application=app, event=EventType.SUBMITTED, actor=actor, data={})
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": S.FORM_OPEN},
            after={"submitted": True},
            request=request,
        )
        form = _forms.get(app.type)
        if form is not None and form.on_submit is not None:
            form.on_submit(app, actor)
        if not engine.start_workflow(app=app, actor=actor, request=request):
            # no active policy: it waits, submitted, for an officer (never lost)
            transitions.set_state(app, S.SUBMITTED, actor=actor, note="no policy")
        # the mock NID check, after the commit (the NID service is an outside call): the
        # verification officer reads the result on the screen (X6.1 audit)
        transaction.on_commit(lambda: _nid_check(app.pk))
        from apps.core import events

        events.emit("application.submitted", payload={"application_id": app.pk}, actor=actor)
    return app


def _nid_check(application_id: Any) -> None:
    """Run the mock NID check for a licence application (advisory: it never blocks).

    The registration workflow does this at the submit; a licence application did not, so the
    verification officer's screen always said "not checked yet" (X6.1 audit).
    """
    from apps.person import services as person_services
    from apps.workflow.models import Application

    app = Application.objects.select_related("applicant_person").filter(pk=application_id).first()
    person = app.applicant_person if app else None
    if app is None or person is None or not person.has_nid:
        return
    try:
        person_services.check_nid(
            actor=None, person=person, application_id=app.pk, mark_verified=False
        )
    except Exception:  # a service that cannot be reached leaves the check as it was
        logger.info("the NID check of the application %s was not done", app.pk, exc_info=True)


# also while the licence fee is unpaid (audit X3): an approved applicant who will not pay must
# have a way out, or the application holds their per-NID place for ever
WITHDRAWABLE = (
    S.APP_FEE_DUE,
    S.FORM_OPEN,
    S.RETURNED,
    S.SUBMITTED,
    S.UNDER_VERIFICATION,
    S.LICENCE_FEE_DUE,
)


def withdraw(
    *, actor: Any, application: Application, reason: str, request: Any = None
) -> Application:
    """The applicant withdraws before the decision, or instead of paying the licence fee; open
    work is cancelled and an unpaid fee is cancelled (``services.withdraw_draft``, the same lock
    order as a payment)."""
    from .services import withdraw_draft

    if application.type not in LICENCE_TYPES:
        raise _err("APPLICATION_TYPE_INVALID")
    return withdraw_draft(
        actor=actor, application=application, reason=reason, request=request, allowed=WITHDRAWABLE
    )


def open_applications_counter(kind: str) -> Any:
    """X2.6/X3.2: the open licence applications of a person for one per-NID kind (a part of that
    kind's count; the application being decided is left out).

    X7.1: an application of a type that registered its own limit kinds (the garage application
    takes a place of the garage **and/or** the charging limit) counts for the kinds its own
    ticks ask for; a type with the one kind of ``NID_KIND`` counts for that kind."""

    # X10.3 audit (block A4): a type with its own rule (the garage application) is counted only
    # by that rule, never also as the one kind of ``NID_KIND``
    def plain_types() -> list[str]:
        return [t for t, k in NID_KIND.items() if k == kind and t not in _limit_kinds]

    def count(
        person: Any, *, exclude_application: Any = None, registered_only: bool = False, **_: Any
    ) -> dict[str, int]:
        if registered_only:
            return {}
        mine = Application.objects.filter(applicant_person=person, state__in=LICENCE_OPEN_STATES)
        if exclude_application is not None:
            mine = mine.exclude(pk=exclude_application)
        renewals = mine.filter(type=T.LICENCE_RENEWAL, form_data__licence__kind=kind)
        lapsed = sum(1 for app in renewals if limit_kind(app.type, app.form_data) is not None)
        plain = mine.filter(type__in=plain_types()).count()
        # the types that register their own kinds: counted only when their ticks ask for this one
        own = 0
        for app_type, rule in _limit_kinds.items():
            for app in mine.filter(type=app_type):
                if kind in rule(app.form_data):
                    own += 1
        return {"open_applications": plain + own + lapsed}

    return count
