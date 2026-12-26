"""Smart plates (X13.3, ADR-X113): the tags of a plate, from the order to the vehicle.

* **Order** (``ensure_order``): when a registration is issued (or the handover starts, by the
  setting ``PLATE_BIND_AT``) the plate's NFC and UHF tags (and a body sticker if
  ``BODY_TAG_REQUIRED``) are drawn from personalised stock, and a print file for the plate maker is
  made: number, QR and the tag ids to laminate.
* **Bind** (``bind_arrived``): the plate arrives; the plate desk scans its QR, taps its NFC and
  reads its UHF; all three must be the tags ordered for it, and are then bound to the registration.
  A bound tag is never moved.
* **Fit** (``fit``): the three-way check (plate QR, plate NFC, chassis chip) must pass, with a
  photo, before the handover code is accepted (``gate_blocks``).
* **Check** (``check``): the same legs, anywhere, and the screen says which level was reached.
* A **replacement plate** blocks the old tags and orders new ones; a registration without chips on
  its plate is an **old plate**.

The plate "object" a tag is bound to is the registration (``BoundType.PLATE`` and the registration
id): a replacement plate keeps the registration, the old tags are blocked, and the constraint "one
live tag of a kind per bound object" holds. Nothing here freezes anything: a mismatch alerts.
"""

import re
from datetime import date
from typing import Any

import segno
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, events, numbering, pdf, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.i18n import bn_digits
from apps.fleet import chassis_policy
from apps.fleet import qr as fleet_qr
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, QrTargetType
from apps.fleet.models import QrToken, Registration

from . import chips, keys, services, verification
from .enums import (
    BoundType,
    CheckLevel,
    PlateOrderKind,
    PlateOrderStatus,
    Reason,
    TagKind,
    TagStatus,
)
from .models import PlateOrder, Tag

ENTITY_ORDER = "tags.plate_order"
OPEN = (PlateOrderStatus.ORDERED, PlateOrderStatus.BOUND)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


# ------------------------------------------------------------------ settings


def _date_setting(key: str) -> date | None:
    raw = str(settings_store.get_value(key) or "").strip()
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def smart_plates_on(today: date | None = None) -> bool:
    """New registrations get smart plates from the cut-over date (empty means not yet)."""
    since = _date_setting("SMART_PLATE_FROM")
    return since is not None and (today or timezone.localdate()) >= since


def bind_at() -> str:
    value = str(settings_store.get_value("PLATE_BIND_AT") or "ISSUANCE")
    return value if value in ("ISSUANCE", "HANDOVER") else "ISSUANCE"


def body_required() -> bool:
    return bool(settings_store.get_value("BODY_TAG_REQUIRED"))


# ------------------------------------------------------------------ the QR


def token_of(text: str) -> str:
    """The token in a scanned plate QR (``…/q/<token>``) or a bare token."""
    text = (text or "").strip()
    if "/q/" in text:
        text = text.rsplit("/q/", 1)[1]
    return re.split(r"[?#/\s]", text, maxsplit=1)[0][:64]


def registration_of_qr(text: str) -> Registration | None:
    """The registration whose live plate QR this is (a re-issued QR no longer resolves)."""
    token = token_of(text)
    if not token:
        return None
    row = (
        QrToken.objects.filter(
            token=token,
            revoked_at__isnull=True,
            target_type=QrTargetType.VEHICLE,
            registration__isnull=False,
        )
        .select_related("registration__vehicle")
        .first()
    )
    return row.registration if row is not None else None


def _qr_image(token: str) -> str:
    uri: str = segno.make(fleet_qr.qr_url(token), error="m").svg_data_uri(
        scale=4, border=2, dark="#000000", light="#ffffff", xmldecl=False
    )
    return uri


def live_token(registration: Registration) -> str:
    row = QrToken.objects.filter(
        registration=registration, revoked_at__isnull=True, target_type=QrTargetType.VEHICLE
    ).first()
    if row is None:
        raise _err("PLATE_QR_INVALID")
    return row.token


# ------------------------------------------------------------------ stock and the order


def stock(kind: str, *, lock: bool = False) -> Any:
    """Personalised, unbound tags of one kind that nobody has been given. A simulated tag is stock
    only while the simulator is on."""
    qs = Tag.objects.filter(kind=kind, status=TagStatus.PERSONALISED, bound_id__isnull=True)
    if not keys.simulator_enabled():
        qs = qs.filter(batch__simulated=False)
    qs = qs.order_by("created_at", "uid")
    return qs.select_for_update(skip_locked=True, of=("self",)) if lock else qs


def _draw(kind: str) -> Tag:
    tag = stock(kind, lock=True).first()
    if tag is None:
        raise _err("PLATE_NO_STOCK", kind=str(TagKind(kind).label))
    return tag


def _live_registration(registration: Registration) -> Registration:
    locked = (
        Registration.objects.select_for_update().select_related("vehicle").get(pk=registration.pk)
    )
    if locked.status not in LIVE_REGISTRATION_STATUSES:
        raise _err("PLATE_REGISTRATION_NOT_LIVE")
    return locked


def _label(tag: Tag | None) -> dict[str, str] | None:
    if tag is None:
        return None
    return {"kind": tag.kind, "uid": tag.uid, "epc": tag.epc or ""}


def _render_print(order: PlateOrder, actor: Any) -> None:
    reg = order.registration
    rows = [
        {"label": "NFC (NTAG 424 DNA)", "uid": order.nfc_tag.uid, "epc": ""},
        {"label": "UHF (UCODE DNA)", "uid": order.uhf_tag.uid, "epc": order.uhf_tag.epc or ""},
    ]
    if order.body_tag is not None:
        rows.append(
            {
                "label": "Body sticker UHF",
                "uid": order.body_tag.uid,
                "epc": order.body_tag.epc or "",
            }
        )
    kind_bn, kind_en = (
        ("নতুন নিবন্ধন", "New registration")
        if order.kind == PlateOrderKind.NEW
        else ("প্রতিস্থাপন প্লেট", "Replacement plate")
    )
    order.print_file = pdf.render(
        "pdf/plate_order.html",
        {
            "order_no": order.order_no,
            "date_bn": bn_digits(timezone.localdate().strftime("%d-%m-%Y")),
            "registration_no": reg.registration_no,
            "plate_no_bn": reg.plate_no_bn,
            "plate_no_en": reg.plate_no_en,
            "qr": _qr_image(order.qr_token),
            "tags": rows,
            "kind_bn": kind_bn,
            "kind_en": kind_en,
        },
        actor=actor,
        name=f"{order.order_no}.pdf",
        app="tags",
    )
    order.save(update_fields=["print_file", "updated_at"])


def create_order(
    *, actor: Any, registration: Registration, kind: str = PlateOrderKind.NEW, note: str = ""
) -> PlateOrder:
    """Draw the plate's tags from stock (all or nothing) and make the plate maker's print file."""
    with transaction.atomic():
        reg = _live_registration(registration)
        orders = PlateOrder.objects.filter(registration=reg)
        if orders.filter(status__in=OPEN).exists() or (
            kind == PlateOrderKind.NEW
            and orders.filter(kind=PlateOrderKind.NEW)
            .exclude(status=PlateOrderStatus.CANCELLED)
            .exists()
        ):
            raise ConflictError.from_code("PLATE_ORDER_EXISTS")
        nfc = _draw(TagKind.PLATE_NFC)
        uhf = _draw(TagKind.PLATE_UHF)
        body = _draw(TagKind.BODY_UHF) if body_required() else None
        order = PlateOrder(
            order_no=numbering.plate_order_no(timezone.localdate().year),
            registration=reg,
            kind=kind,
            qr_token=live_token(reg),
            nfc_tag=nfc,
            uhf_tag=uhf,
            body_tag=body,
            note=(note or "")[:300],
        )
        order.stamp(actor)
        try:
            with transaction.atomic():
                order.save()
        except IntegrityError as exc:  # another request made the order first
            raise ConflictError.from_code("PLATE_ORDER_EXISTS") from exc
        order.nfc_tag = services.issue(actor=actor, tag=nfc, note=order.order_no)
        order.uhf_tag = services.issue(actor=actor, tag=uhf, note=order.order_no)
        if body is not None:
            order.body_tag = services.issue(actor=actor, tag=body, note=order.order_no)
        _render_print(order, actor)
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity=ENTITY_ORDER,
            entity_id=order.pk,
            after={
                "order_no": order.order_no,
                "registration": reg.registration_no,
                "kind": kind,
                "tags": [t.uid for t in (nfc, uhf, body) if t is not None],
            },
        )
    return order


def ensure_order(*, actor: Any, registration: Registration) -> PlateOrder | None:
    """The new registration's order, made once; None when the stock is short (the plate desk then
    orders it by hand once tags arrive). Never raises for a missing stock."""
    existing = (
        PlateOrder.objects.filter(registration=registration, kind=PlateOrderKind.NEW)
        .exclude(status=PlateOrderStatus.CANCELLED)
        .first()
    )
    if existing is not None:
        return existing
    try:
        return create_order(actor=actor, registration=registration, kind=PlateOrderKind.NEW)
    except BusinessRuleError as exc:
        if exc.code in ("PLATE_NO_STOCK", "PLATE_REGISTRATION_NOT_LIVE"):
            return None
        raise
    except ConflictError:
        return PlateOrder.objects.filter(registration=registration).first()


# ------------------------------------------------------------------ binding when the plate arrives


def _nfc_leg(
    url: str, *, context: verification.Context, actor: Any, place: str
) -> tuple[verification.TagCheck, str]:
    """One NFC tap and the reason it fails *for a plate or chassis chip* ("" = pass): a closed
    tamper loop is needed whatever ``TAG_TAMPER_POLICY`` says (as for the chassis chip)."""
    check = verification.verify_nfc(url, context=context, actor=actor, place=place)
    return check, chips._judged(check)


def bind_arrived(
    *,
    actor: Any,
    order: PlateOrder,
    qr: str,
    nfc_url: str,
    uhf: verification.UhfRead,
    body: verification.UhfRead | None = None,
) -> PlateOrder:
    """The plate arrived from the maker. Its QR must be the registration's, its NFC and UHF the
    tags drawn for it (checked cryptographically, as any tap): then they are bound to the
    registration. Nothing is bound if any one fails (the failed checks are still recorded)."""
    order = PlateOrder.objects.select_related(
        "registration__vehicle", "nfc_tag", "uhf_tag", "body_tag"
    ).get(pk=order.pk)
    if order.status != PlateOrderStatus.ORDERED:
        raise _err("PLATE_ORDER_STATE")
    reg = order.registration
    found = registration_of_qr(qr)
    if found is None or found.pk != reg.pk or token_of(qr) != order.qr_token:
        raise _err("PLATE_QR_INVALID")
    place = f"plate {order.order_no}"
    nfc, nfc_reason = _nfc_leg(nfc_url, context=verification.Context(), actor=actor, place=place)
    _expect(nfc, nfc_reason, order.nfc_tag, "NFC")
    uhf_check = verification.verify_uhf(uhf, actor=actor, place=place)
    _expect(uhf_check, "" if uhf_check.ok else uhf_check.reason, order.uhf_tag, "UHF")
    if order.body_tag is not None:
        if body is None:
            raise _err("PLATE_TAG_MISMATCH", what="body sticker")
        body_check = verification.verify_uhf(body, actor=actor, place=place)
        _expect(body_check, "" if body_check.ok else body_check.reason, order.body_tag, "body")
    with transaction.atomic():
        locked = PlateOrder.objects.select_for_update().get(pk=order.pk)
        if locked.status != PlateOrderStatus.ORDERED:
            raise _err("PLATE_ORDER_STATE")
        services.bind(actor=actor, tag=locked.nfc_tag, bound_type=BoundType.PLATE, bound_id=reg.pk)
        services.bind(actor=actor, tag=locked.uhf_tag, bound_type=BoundType.PLATE, bound_id=reg.pk)
        if locked.body_tag is not None:
            services.bind(
                actor=actor,
                tag=locked.body_tag,
                bound_type=BoundType.BODY,
                bound_id=reg.vehicle_id,
            )
        locked.status = PlateOrderStatus.BOUND
        locked.bound_at = timezone.now()
        locked.bound_by = actor
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_ORDER,
            entity_id=locked.pk,
            before={"status": PlateOrderStatus.ORDERED},
            after={"status": PlateOrderStatus.BOUND, "registration": reg.registration_no},
        )
    return locked


def _expect(check: verification.TagCheck, reason: str, ordered: Tag, what: str) -> None:
    """The tap was good and was the tag ordered for this plate, or the bind stops."""
    if reason:
        raise _err("PLATE_CHECK_FAILED", what=what, reason=chips.reason_text(reason)[1])
    if check.tag is None or check.tag.pk != ordered.pk:
        raise _err("PLATE_TAG_MISMATCH", what=what)


# ------------------------------------------------------------------ the legs of a check


def _result(reg: Registration | None, level: str, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "level": level,
        "rfid_checked": level != CheckLevel.QR_ONLY,
        "registration": (
            {
                "id": str(reg.pk),
                "registration_no": reg.registration_no,
                "plate_no_bn": reg.plate_no_bn,
                "vehicle_id": str(reg.vehicle_id),
            }
            if reg is not None
            else None
        ),
        "ok": True,
        "reason": "",
        "reason_text": {"bn": "", "en": ""},
        "retry": False,
        "smart": False,
        "legs": {},
    }
    out.update(extra)
    return out


def is_smart(registration: Registration) -> bool:
    """The registration's plate carries a live bound NFC tag (else it is an old plate)."""
    return (
        Tag.objects.filter(
            kind=TagKind.PLATE_NFC, bound_type=BoundType.PLATE, bound_id=registration.pk
        )
        .exclude(status__in=[TagStatus.BLOCKED, TagStatus.RETIRED])
        .exists()
    )


def _leg(check: verification.TagCheck, reason: str) -> dict[str, Any]:
    bn, en = chips.reason_text(reason) if reason else ("", "")
    return {
        "ok": not reason,
        "reason": reason,
        "reason_text": {"bn": bn, "en": en},
        "uid": check.uid,
        "match": check.match,
        "tamper": check.tamper,
    }


def _alert(reg: Registration, reason: str, place: str, actor: Any) -> None:
    if reason in chips.MISMATCH_REASONS or reason in (
        Reason.QR_MISMATCH,
        Reason.WRONG_PLATE_TAG,
        Reason.TAG_BLOCKED,  # a lost or replaced plate that is back on the road (audit X13)
        Reason.TAG_RETIRED,
    ):
        events.emit(
            "plate.mismatch",
            payload={"registration": str(reg.pk), "reason": reason, "place": place},
            actor=actor,
        )


def _run_legs(
    reg: Registration, *, nfc_url: str, chassis_url: str, actor: Any, place: str
) -> dict[str, Any]:
    """The NFC and chassis legs against the registration the QR named. The chassis chip is asked
    for only when the vehicle's chassis has one (older chassis have none), but a chip that **is**
    tapped is always read: on a vehicle without one it can only be another vehicle's (B-133)."""
    out = _result(reg, CheckLevel.QR_ONLY)
    chassis_id = reg.vehicle.chassis_master_id
    has_chip = chassis_id is not None and chips.has_chip(chassis_id)
    needs_chip = has_chip and chassis_policy.active().chip
    out["smart"] = is_smart(reg)
    out["chip_required"] = needs_chip
    nfc_ok = chip_ok = False
    first_reason = ""
    if nfc_url:
        check, reason = _nfc_leg(
            nfc_url, context=verification.Context(plate_id=reg.pk), actor=actor, place=place
        )
        out["legs"]["nfc"] = _leg(check, reason)
        nfc_ok = not reason
        first_reason = reason
        if reason and reason not in chips.RETRY_REASONS:
            _alert(reg, reason, place, actor)
        if reason in chips.RETRY_REASONS:
            out["retry"] = True
    # X16: the switch decides whether a missing tap blocks; a chip that is tapped is always read
    if chassis_url:
        check, reason = _nfc_leg(
            chassis_url,
            # only a chassis chip of this chassis passes. A vehicle without a chassis record names
            # itself, which no chip is bound to: an empty context would mean "not checked"
            context=verification.Context(chassis_id=chassis_id or reg.vehicle_id),
            actor=actor,
            place=place,
        )
        out["legs"]["chip"] = _leg(check, reason)
        chip_ok = not reason
        first_reason = first_reason or reason
        if reason and reason not in chips.RETRY_REASONS:
            _alert(reg, reason, place, actor)
        if reason in chips.RETRY_REASONS:
            out["retry"] = True
    out["level"] = (
        CheckLevel.QR_NFC_CHIP
        if nfc_ok and chip_ok
        else CheckLevel.QR_NFC
        if nfc_ok
        else CheckLevel.QR_ONLY
    )
    out["rfid_checked"] = nfc_ok
    if first_reason:
        out["ok"] = False
        out["reason"] = first_reason
        bn, en = chips.reason_text(first_reason)
        out["reason_text"] = {"bn": bn, "en": en}
    return out


def check(*, actor: Any, qr: str, nfc_url: str = "", chassis_url: str = "") -> dict[str, Any]:
    """A check anywhere: QR only (shows the registration, says RFID was not checked), QR and the
    plate's NFC (the plate is genuine and unmoved), or with the chassis chip too (it belongs to
    this vehicle). Every tap is recorded by the engine; a mismatch alerts, nothing is frozen."""
    reg = registration_of_qr(qr)
    if reg is None:
        out = _result(None, CheckLevel.QR_ONLY, ok=False, reason=Reason.QR_UNKNOWN)
        out["reason_text"] = dict(
            zip(("bn", "en"), chips.reason_text(Reason.QR_UNKNOWN), strict=True)
        )
        return out
    result = _run_legs(
        reg, nfc_url=nfc_url, chassis_url=chassis_url, actor=actor, place="plate check"
    )
    result["old_plate"] = not result["smart"]  # "পুরোনো প্লেট": no chip on this plate
    return result


def check_registration(*, actor: Any, registration: Registration, nfc_url: str) -> dict[str, Any]:
    """The plate's NFC against a registration the officer has open (the mobile app, M7.1)."""
    return _run_legs(
        registration, nfc_url=nfc_url, chassis_url="", actor=actor, place="officer app"
    )


# ------------------------------------------------------------------ fitting: the three-way check


def fit(
    *, actor: Any, order: PlateOrder, qr: str, nfc_url: str, chassis_url: str = "", photo_id: Any
) -> dict[str, Any]:
    """The plate is on the vehicle: the three-way check (QR, plate NFC, chassis chip) must pass,
    with a photo. A failed check is recorded and alerts but is not final: the desk taps again.
    Returns the check result; ``ok`` says whether the order is now fitted."""
    order = PlateOrder.objects.select_related("registration__vehicle").get(pk=order.pk)
    if order.status != PlateOrderStatus.BOUND:
        raise _err("PLATE_ORDER_STATE")
    photo = chips._own_file(actor, photo_id) if photo_id else None
    if photo is None:
        raise _err("PLATE_PHOTO_REQUIRED")
    reg = order.registration
    found = registration_of_qr(qr)
    if found is None or found.pk != reg.pk or token_of(qr) != order.qr_token:
        raise _err("PLATE_QR_INVALID")
    chassis_id = reg.vehicle.chassis_master_id
    if (
        chassis_id is not None
        and chassis_policy.active().chip
        and chips.has_chip(chassis_id)
        and not chassis_url
    ):
        raise _err("PLATE_CHIP_TAP_REQUIRED")
    result = _run_legs(
        reg,
        nfc_url=nfc_url,
        chassis_url=chassis_url,
        actor=actor,
        place=f"fitting {order.order_no}",
    )
    # the NFC tapped must be the plate ordered for this registration (a real plate NFC of another
    # registration already fails the context check; a second tag of this one is refused too)
    if result["ok"] and result["level"] == CheckLevel.QR_ONLY:
        result["ok"] = False
        result["reason"] = Reason.NOT_BOUND
        result["reason_text"] = dict(
            zip(("bn", "en"), chips.reason_text(Reason.NOT_BOUND), strict=True)
        )
    if not result["ok"] or result["retry"]:
        return result
    with transaction.atomic():
        locked = PlateOrder.objects.select_for_update().get(pk=order.pk)
        if locked.status != PlateOrderStatus.BOUND:
            raise _err("PLATE_ORDER_STATE")
        locked.status = PlateOrderStatus.FITTED
        locked.fitted_at = timezone.now()
        locked.fitted_by = actor
        locked.fit_photo = photo
        locked.fit_check = {
            "level": result["level"],
            "chip_required": result["chip_required"],
            "checked_at": timezone.now().isoformat(),
            "checked_by": str(getattr(actor, "pk", "")),
        }
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_ORDER,
            entity_id=locked.pk,
            before={"status": PlateOrderStatus.BOUND},
            after={"status": PlateOrderStatus.FITTED, "level": result["level"]},
        )
    return result


def gate_blocks(registration: Registration | Any) -> bool:
    """The handover of a new registration waits for the plate's three-way check: true while its
    new-registration order is not yet fitted (a registration with no order is an old plate)."""
    # a duplicate plate cancels an unfitted new order and orders a replacement: that one gates
    # the handover too (audit X13), or a registration could be handed over with no check at all
    return PlateOrder.objects.filter(
        registration_id=registration.pk,
        kind__in=[PlateOrderKind.NEW, PlateOrderKind.REPLACEMENT],
        status__in=[PlateOrderStatus.ORDERED, PlateOrderStatus.BOUND],
    ).exists()


def gate(registration: Registration | Any) -> None:
    if gate_blocks(registration):
        raise _err("PLATE_THREE_WAY_REQUIRED")


# ------------------------------------------------------------------ replacement and old plates


def replace_for_duplicate(*, actor: Any, registration: Registration) -> PlateOrder | None:
    """A duplicate plate was approved: the old plate's tags are blocked (a lost plate must never
    pass again) and a new order draws new ones. A registration with an old plate gets a smart one
    when smart plates are on. If the stock is short the old tags stay blocked and the plate desk
    orders when tags arrive."""
    live = Tag.objects.filter(bound_type=BoundType.PLATE, bound_id=registration.pk).exclude(
        status__in=[TagStatus.BLOCKED, TagStatus.RETIRED]
    )
    open_orders = PlateOrder.objects.filter(registration=registration, status__in=OPEN)
    if not live.exists() and not open_orders.exists() and not smart_plates_on():
        return None
    with transaction.atomic():
        for tag in list(live):
            services.block(actor=actor, tag=tag, reason="Duplicate plate issued", automatic=True)
        for order in list(open_orders.select_for_update()):
            open_status = order.status
            for ordered in (order.nfc_tag, order.uhf_tag, order.body_tag):
                if ordered is not None and ordered.status not in (
                    TagStatus.BLOCKED,
                    TagStatus.RETIRED,
                ):
                    services.block(
                        actor=actor, tag=ordered, reason="Duplicate plate issued", automatic=True
                    )
            order.status = PlateOrderStatus.CANCELLED
            order.stamp(actor)
            order.save()
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity=ENTITY_ORDER,
                entity_id=order.pk,
                before={"status": str(open_status)},
                after={"status": PlateOrderStatus.CANCELLED, "why": "duplicate plate"},
            )
    try:
        return create_order(
            actor=actor,
            registration=registration,
            kind=PlateOrderKind.REPLACEMENT,
            note="Duplicate plate",
        )
    except BusinessRuleError as exc:
        if exc.code in ("PLATE_NO_STOCK", "PLATE_REGISTRATION_NOT_LIVE"):
            return None
        raise


def past_deadline() -> bool:
    deadline = _date_setting("SMART_PLATE_DEADLINE")
    return deadline is not None and timezone.localdate() >= deadline


def old_plates(*, overdue_only: bool = False) -> Any:
    """Live registrations whose plate has no live NFC tag ("পুরোনো প্লেট"), oldest first. The
    deadline (``SMART_PLATE_DEADLINE``) marks which are due for a call-in."""
    smart = Tag.objects.filter(kind=TagKind.PLATE_NFC, bound_type=BoundType.PLATE).exclude(
        status__in=[TagStatus.BLOCKED, TagStatus.RETIRED]
    )
    qs = (
        Registration.objects.filter(status__in=LIVE_REGISTRATION_STATUSES)
        .exclude(pk__in=smart.values("bound_id"))
        .exclude(  # a plate that is on order or arrived is not an old plate (audit X13)
            pk__in=PlateOrder.objects.filter(status__in=OPEN).values("registration_id")
        )
        .select_related("owner_person", "op_zone")
        .order_by("first_registered_on", "registration_no")
    )
    deadline = _date_setting("SMART_PLATE_DEADLINE")
    if overdue_only:
        qs = qs.none() if deadline is None or timezone.localdate() < deadline else qs
    return qs


# ------------------------------------------------------------------ event hooks


def on_registration_issued(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """``registration.issued``: draw the plate's tags now, when the setting says so."""
    if not smart_plates_on() or bind_at() != "ISSUANCE":
        return
    reg_id = payload.get("registration_id")
    reg = Registration.objects.filter(pk=reg_id).first() if reg_id else None
    if reg is not None:
        ensure_order(actor=None, registration=reg)


def on_handover_start(*, actor: Any, registration: Registration) -> None:
    """The handover starts: draw the tags now if the setting says so (and they are not drawn)."""
    if smart_plates_on() and bind_at() == "HANDOVER":
        ensure_order(actor=actor, registration=registration)
