"""The Form-1 PDF (Schedule I of S.R.O. 384-Law/2026, ``docs/legal``), made when Form-1 is
submitted (W5.3) and made again with the fitness certificate attached (W6.2).

It carries the addressee, items 1 to 17 with the applicant's values, the declaration, the
signature image and the date, all in Bangla: the form prints no English of its own, English
shows only where the value comes from the data (items 2, 10, 12, 13, 14 and numbers). The NID is
printed in full (ADR-X01).
"""

import base64
import io
import logging
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.compliance.documents import date_bn
from apps.core import audit, pdf, pii, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.core.models import File

from .enums import ISSUING_TYPES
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
        if len(data) > _MAX_SIGNATURE_BYTES:  # read_object stops at the limit: a cut picture
            return ""
        from PIL import Image

        with Image.open(io.BytesIO(data)) as picture:
            picture.load()
            out = io.BytesIO()
            picture.convert("RGBA").save(out, "PNG")  # one format the PDF engine always reads
    except Exception:
        logger.warning("signature of %s not readable for Form-1", app.pk, exc_info=True)
        return ""
    return f"data:image/png;base64,{base64.b64encode(out.getvalue()).decode()}"


def _model_name(model_id: Any) -> str:
    from apps.fleet.models import ApprovedModel

    if not model_id:
        return ""
    found = ApprovedModel.objects.filter(pk=str(model_id)).first()
    return found.model_name if found else ""


def _certificate(app: Application) -> dict[str, str]:
    """The valid fitness certificate of this application (item 17 of Form-1, W6.2)."""
    from apps.compliance import selectors as compliance

    cert = compliance.application_certificate(app.vehicle_id, app.pk) if app.vehicle_id else None
    if cert is None or cert.issued_on is None or cert.valid_until is None:
        return {}
    return {
        "fitness_cert_no": cert.cert_no,
        "fitness_cert_date_bn": date_bn(cert.issued_on),
        "fitness_valid_until_bn": date_bn(cert.valid_until),
    }


def _registration_no(app: Application) -> str:
    """The registration number once the registration is issued (blank before, W7.2)."""
    if not app.registration_id:
        return ""
    from apps.fleet.models import Registration

    reg = Registration.objects.filter(pk=app.registration_id).only("registration_no").first()
    return reg.registration_no if reg else ""


def _chassis_typed(app: Application, block: dict[str, Any]) -> bool:
    """X16: the applicant typed a chassis number that the system does not have (still true after
    DSCC added it to the master later: the line says how the application arrived)."""
    vehicle = app.vehicle
    if vehicle is not None:
        return vehicle.chassis_source == "MANUAL"
    return block.get("chassis_source") == "MANUAL"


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
    # the vehicle row; when none was made (a duplicate chassis is only flagged), what was entered
    vdata = block.get("vehicle") or {}
    summary = block.get("summary") or {}
    if vehicle is not None:
        maker = vehicle.manufacturer_name_text or ""
        model_name = vehicle.model.model_name if vehicle.model else vehicle.model_name_text
        chassis_no, motor_no = vehicle.chassis_no, vehicle.motor_no
        insurance = vehicle.insurance_policy_no
    else:
        maker = str(vdata.get("manufacturer_name_text") or "")
        model_name = _model_name(vdata.get("model"))
        chassis_no, motor_no = summary.get("chassis_no", ""), summary.get("motor_no", "")
        insurance = str(vdata.get("insurance_policy_no") or "")
    purchase = purchase_summary(app) or {}
    battery = block.get("applicant_battery") or {}
    capacity = vehicle.passenger_capacity if vehicle else summary.get("capacity")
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
        "nid": pii.plain_nid(person) if person else "",
        "capacity_bn": bn_digits(capacity) if capacity else "",
        "maker": maker,
        "model_name": model_name,
        "chassis_no": chassis_no,
        "motor_no": motor_no,
        "chassis_typed": _chassis_typed(app, block),  # X16: not in the chassis master
        "insurance_policy_no": insurance,
        **_certificate(app),
        "battery_serial": battery.get("serial_no", ""),
        "battery_capacity_ah": battery.get("capacity_ah", ""),
        "form_receipt_no": purchase.get("receipt_no") or "",
        "form_legacy": bool(purchase.get("legacy")),
        "zone": app.op_zone.name_bn if app.op_zone else "",
        "registration_no": _registration_no(app),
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
    if app.type not in ISSUING_TYPES:  # a service or a transfer is not an application on Form-1
        raise BusinessRuleError.from_code("FORM1_NOT_FOR_THIS_REQUEST")
    if app.form1_file_id is not None and app.form1_file is not None:
        return app.form1_file
    return render(app, actor=actor)
