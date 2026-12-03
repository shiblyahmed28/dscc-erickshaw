"""X5.4: the manufacturer's sale of a chassis (REVISION_X §8.2).

The sale names who may register the chassis: either a one-time sale code or the buyer's NID. The
code is returned once, printed on the invoice PDF made at that moment, and only its keyed hash is
stored; **the PDF with the code is never stored**. A reprint has no code; a new code replaces the
old one. Sale records are never changed or deleted: a later record closes the earlier one."""

import secrets
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, pdf, pii, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits

from . import chassis_services, manufacturers
from .enums import ChassisApproval, ChassisStatus, SaleMethod
from .models import Battery, ChassisMaster, ChassisSale, Manufacturer

# no 0/O and 1/I: the buyer types the code from paper
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ENTITY = "fleet.chassis_sale"


def new_code() -> str:
    length = int(settings_store.get_value("CHASSIS_SALE_CODE_LENGTH"))
    text = "".join(secrets.choice(ALPHABET) for _ in range(length))
    return "-".join(text[i : i + 5] for i in range(0, length, 5))


def current_sale(chassis: ChassisMaster) -> ChassisSale | None:
    return ChassisSale.objects.filter(chassis=chassis, is_current=True).first()


def _sellable(maker: Manufacturer, chassis_id: Any) -> ChassisMaster:
    """The maker's own chassis, locked: approved, free and not frozen."""
    locked = (
        ChassisMaster.objects.select_for_update(of=("self",))
        .select_related("manufacturer")
        .get(pk=chassis_id, manufacturer=maker)
    )
    if locked.frozen_at is not None:
        raise BusinessRuleError.from_code("CHASSIS_FROZEN")
    if (
        locked.approval_status != ChassisApproval.APPROVED
        or locked.status != ChassisStatus.AVAILABLE
    ):
        raise BusinessRuleError.from_code("CHASSIS_SALE_NOT_ALLOWED")
    return locked


def _after(sale: ChassisSale) -> dict[str, Any]:
    # neither the code nor the NID goes into the audit log
    return {
        "chassis": str(sale.chassis_id),
        "method": sale.method,
        "dealer_name": sale.dealer_name,
        "sold_on": str(sale.sold_on),
        "invoice_no": sale.invoice_no,
        "code_count": sale.code_count,
    }


@transaction.atomic
def record_sale(
    *,
    actor: Any,
    maker: Manufacturer,
    chassis: ChassisMaster,
    method: str,
    dealer_name: str,
    sold_on: date,
    invoice_no: str,
    buyer_nid: str = "",
    request: Any = None,
) -> tuple[ChassisSale, str, bytes]:
    """Record (or replace) the sale. Returns the sale, the new code ("" for a sale by NID) and
    the invoice PDF."""
    manufacturers.assert_licence_valid(maker)
    method = SaleMethod(method).value
    dealer = (dealer_name or "").strip()[:150]
    number = (invoice_no or "").strip()[:60]
    if not dealer or not number or sold_on is None or sold_on > timezone.localdate():
        raise BusinessRuleError.from_code("CHASSIS_SALE_FIELDS")
    nid = pii.validate_nid(buyer_nid) if method == SaleMethod.NID else ""
    locked = _sellable(maker, chassis.pk)
    chassis_services.close_sales(actor=actor, chassis=locked, request=request)
    code = new_code() if method == SaleMethod.CODE else ""
    sale = ChassisSale(
        chassis=locked,
        method=method,
        dealer_name=dealer,
        sold_on=sold_on,
        invoice_no=number,
        code_issued_at=timezone.now() if code else None,
        code_count=1 if code else 0,
    )
    if nid:
        sale.buyer_nid_encrypted = pii.encrypt(nid)
        sale.buyer_nid_hash = pii.nid_hash(nid)
        sale.buyer_nid_last4 = nid[-4:]
    sale.stamp(actor)
    sale.save()
    # what the citizen check reads: the hash of exactly one of the two
    locked = chassis_services.set_sale(
        actor=actor,
        chassis=locked,
        sale_code=code,
        buyer_nid=nid,
        request=request,
        from_sale=True,
    )
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity=ENTITY,
        entity_id=sale.pk,
        after=_after(sale),
        request=request,
    )
    return sale, code, invoice_pdf(sale, locked, code)


@transaction.atomic
def regenerate_code(
    *, actor: Any, maker: Manufacturer, chassis: ChassisMaster, request: Any = None
) -> tuple[ChassisSale, str, bytes]:
    """A new code for the current sale; the old one stops working."""
    manufacturers.assert_licence_valid(maker)
    locked = _sellable(maker, chassis.pk)
    sale = current_sale(locked)
    if sale is None:
        raise BusinessRuleError.from_code("CHASSIS_NO_SALE")
    if sale.method != SaleMethod.CODE:
        raise BusinessRuleError.from_code("CHASSIS_SALE_NO_CODE")
    code = new_code()
    sale.code_issued_at = timezone.now()
    sale.code_count += 1
    sale.stamp(actor)
    sale.save()
    locked = chassis_services.set_sale(
        actor=actor, chassis=locked, sale_code=code, request=request, from_sale=True
    )
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity=ENTITY,
        entity_id=sale.pk,
        after=_after(sale),
        request=request,
    )
    return sale, code, invoice_pdf(sale, locked, code)


def reprint(*, maker: Manufacturer, chassis: ChassisMaster) -> tuple[ChassisSale, bytes]:
    """The current invoice again, without the code (it cannot be shown: only its hash is kept)."""
    if chassis.manufacturer_id != maker.pk:
        raise BusinessRuleError.from_code("CHASSIS_NOT_FOUND")
    sale = current_sale(chassis)
    if sale is None:
        raise BusinessRuleError.from_code("CHASSIS_NO_SALE")
    return sale, invoice_pdf(sale, chassis, "")


def invoice_pdf(sale: ChassisSale, chassis: ChassisMaster, code: str) -> bytes:
    maker = chassis.manufacturer
    battery = Battery.objects.filter(chassis=chassis).first()
    return pdf.render_bytes(
        "pdf/chassis_sale_invoice.html",
        {
            "maker_name_bn": maker.name_bn,
            "maker_name_en": maker.name_en,
            "licence_no": maker.licence_no,
            "invoice_no": sale.invoice_no,
            "dealer_name": sale.dealer_name,
            "sold_on_bn": bn_digits(f"{sale.sold_on:%d/%m/%Y}"),
            "sold_on_en": f"{sale.sold_on:%d/%m/%Y}",
            "chassis_no": chassis.chassis_no_raw or chassis.chassis_no,
            "motor_no": chassis.motor_no_raw or chassis.motor_no,
            "controller_no": chassis.controller_no,
            "battery_serial": battery.serial_no if battery else "",
            "speedometer_no": chassis.speedometer_no,
            "model": chassis.model,
            "method": sale.method,
            "buyer_nid": pii.plain_nid(sale),
            "sale_code": code,
        },
    )
