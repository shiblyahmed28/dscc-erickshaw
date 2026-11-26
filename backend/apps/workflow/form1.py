"""The Form-1 PDF (Schedule I of S.R.O. 384-Law/2026, ``docs/legal``), made when Form-1 is
submitted (W5.3) and made again with the fitness certificate attached (W6.2).

It carries the addressee, items 1 to 17 with the applicant's values, the declaration, the
signature image and the date, all in Bangla: the form prints no English of its own, English
shows only where the value comes from the data (items 2, 10, 12, 13, 14 and numbers). The NID is
printed masked (dots and the last four digits): the full number stays behind the audited reveal
(AGENTS.md hard rule 2).
"""

import base64
import logging
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.compliance.documents import date_bn
from apps.core import audit, pdf, storage
from apps.core.enums import AuditAction
from apps.core.i18n import bn_digits
from apps.core.models import File

from .models import Application

logger = logging.getLogger(__name__)

# Schedule I item 9 (Bangla only: the form prints no English of its own)
EDUCATION: dict[str, str] = {
    "NONE": "প্রাতিষ্ঠানিক শিক্ষা নেই",
    "PSC": "প্রাথমিক সমাপনী (পিএসসি)",
    "JSC": "জুনিয়র স্কুল সার্টিফিকেট (জেএসসি)",
    "SSC": "মাধ্যমিক (এসএসসি)",
    "HSC": "উচ্চ মাধ্যমিক (এইচএসসি)",
    "DIPLOMA": "ডিপ্লোমা",
    "HONOURS": "স্নাতক (অনার্স)",
    "MASTERS": "স্নাতকোত্তর",
    "PHD": "পিএইচডি",
    "OTHER": "অন্যান্য",
}
_MAX_SIGNATURE_BYTES = 5 * 1024 * 1024


def age_on(dob: date, on: date) -> int:
    return on.year - dob.year - ((on.month, on.day) < (dob.month, dob.day))


def _signature_data_uri(app: Application) -> str:
    """The signature picture as an inline image (empty when it is missing or unreadable)."""
    doc = (
        app.documents.filter(doc_type="OTHER", subtype="SIGNATURE", file__isnull=False)
        .select_related("file")
        .order_by("-created_at")
        .first()
    )
    if doc is None or doc.file is None:
        return ""
    try:
        data = storage.read_object(doc.file.object_key, max_bytes=_MAX_SIGNATURE_BYTES)
    except Exception:
        logger.warning("signature of %s not readable for Form-1", app.pk, exc_info=True)
        return ""
    return f"data:{doc.file.mime_type};base64,{base64.b64encode(data).decode()}"


def _masked_nid(person: Any) -> str:
    return f"••••{person.nid_last4}" if person.nid_last4 else ""


def build_context(app: Application) -> dict[str, Any]:
    """Everything the template prints (testable without rendering)."""
    from .forms import purchase_summary

    person = app.applicant_person
    vehicle = app.vehicle
    form = app.form_data or {}
    block = form.get("vehicle") or {}
    on = timezone.localdate(app.submitted_at) if app.submitted_at else timezone.localdate()
    education = EDUCATION.get(person.education, "") if person else ""
    if person and person.education == "OTHER" and person.education_other:
        education = f"{education}: {person.education_other}"
    maker = ""
    model_name = ""
    if vehicle is not None:
        maker = vehicle.manufacturer_name_text or ""
        model_name = vehicle.model.model_name if vehicle.model else ""
    purchase = purchase_summary(app) or {}
    battery = block.get("applicant_battery") or {}
    capacity = vehicle.passenger_capacity if vehicle else None
    return {
        "application_no": app.application_no,
        "on_bn": date_bn(on),
        "name_bn": person.name_bn if person else "",
        "name_en": (person.name_en or "").upper() if person else "",
        "father": person.father_name if person else "",
        "mother": person.mother_name if person else "",
        "dob_bn": date_bn(person.date_of_birth) if person else "",
        "age_bn": bn_digits(age_on(person.date_of_birth, on)) if person else "",
        "present_address": person.present_address if person else "",
        "permanent_address": person.permanent_address if person else "",
        "education_bn": education,
        "nid_masked": _masked_nid(person) if person else "",
        "capacity_bn": bn_digits(capacity) if capacity else "",
        "maker": maker,
        "model_name": model_name,
        "chassis_no": vehicle.chassis_no if vehicle else "",
        "motor_no": vehicle.motor_no if vehicle else "",
        "insurance_policy_no": vehicle.insurance_policy_no if vehicle else "",
        "battery_serial": battery.get("serial_no", ""),
        "battery_capacity_ah": battery.get("capacity_ah", ""),
        "form_receipt_no": purchase.get("receipt_no") or "",
        "form_legacy": bool(purchase.get("legacy")),
        "zone": app.op_zone.name_bn if app.op_zone else "",
        "signature": _signature_data_uri(app),
    }


def render(app: Application, *, actor: Any = None) -> File:
    """Render the Form-1 PDF and keep it on the application (a new version replaces the link; the
    old file stays in storage)."""
    file = pdf.render(
        "pdf/form1.html",
        build_context(app),
        actor=actor,
        name=f"form1-{app.application_no}.pdf",
        app="workflow",
    )
    with transaction.atomic():
        Application.objects.filter(pk=app.pk).update(
            form1_file=file, form1_generated_at=timezone.now()
        )
        audit.record(
            actor=actor if getattr(actor, "pk", None) else None,
            action=AuditAction.CREATE,
            entity="workflow.form1",
            entity_id=app.pk,
            after={"document": "form1_pdf", "application_no": app.application_no},
        )
    app.form1_file = file
    return file


def render_after_commit(application_id: Any) -> None:
    """Called when Form-1 was submitted; a failure never undoes the submission (the PDF is made on
    request by ``ensure``)."""
    try:
        app = (
            Application.objects.select_related("applicant_person", "vehicle", "op_zone")
            .filter(pk=application_id)
            .first()
        )
        if app is not None:
            render(app)
    except Exception:
        logger.exception("Form-1 PDF failed for %s; it will be made on request", application_id)


def link(app: Application, *, actor: Any, request: Any = None) -> dict[str, Any]:
    """A five-minute link to the Form-1 PDF (made now if it is missing), audited as a document
    read."""
    file = ensure(app, actor=actor)
    url, expires = storage.presign_get(file.object_key, file.original_name)
    audit.record(
        actor=actor,
        action=AuditAction.VIEW_SENSITIVE,
        entity="workflow.form1",
        entity_id=app.pk,
        after={"document": "form1_pdf"},
        request=request,
    )
    return {"url": url, "expires_at": expires.isoformat(), "application_no": app.application_no}


def ensure(app: Application, *, actor: Any = None) -> File:
    """The Form-1 PDF, made now when it does not exist yet."""
    if app.form1_file_id is not None and app.form1_file is not None:
        return app.form1_file
    return render(app, actor=actor)
