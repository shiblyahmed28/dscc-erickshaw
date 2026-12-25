"""``/citizen/my-applications/{id}/form/`` (M4.1): the registration form as the mobile app draws it.

One answer carries what the web wizard works out from several calls: the steps with their names,
the first one still to do, what was saved, the papers wanted, the choices and the words. Each step
is saved with the web's own call (``PUT /citizen/applications/{id}/steps/{step}/``), so the rules
stay in ``workflow.steps``."""

from typing import Any

from django.conf import settings

from apps.core import files
from apps.finance.enums import InvoiceStatus
from apps.fleet import chassis_policy
from apps.fleet.enums import Shift
from apps.notify import labels
from apps.workflow import billing, steps
from apps.workflow.enums import ApplicationState
from apps.workflow.required_documents import documents_of
from apps.workflow.serializers import clean_form_data

from .serializers import citizen_errors, citizen_warnings

STEP_NAMES: dict[str, tuple[str, str]] = {
    "vehicle": ("গাড়ির তথ্য", "Vehicle"),
    "zone_garage": ("অঞ্চল ও গ্যারেজ", "Zone and garage"),
    "drivers": ("চালক", "Drivers"),
    "documents": ("কাগজপত্র", "Documents"),
    "declaration": ("দেখে নিন ও জমা দিন", "Check and submit"),
}
# as the web wizard names each paper (``applications.json documents.items``)
DOCUMENT_NAMES: dict[str, tuple[str, str]] = {
    "nid_copy": ("সত্যায়িত এনআইডি কপি", "Attested NID copy"),
    "photo": ("পাসপোর্ট সাইজ ছবি (২টি)", "Passport-size photographs (2)"),
    "signature": (
        "আপনার স্বাক্ষর (সাদা কাগজে স্বাক্ষরের ছবি)",
        "Your signature (a picture of your signature on white paper)",
    ),
    "vehicle_proof": (
        "রাস্তায় চলমান ই-রিকশাটি আপনার, তার প্রমাণ (রশিদ, দলিল বা হলফনামা)",
        "Proof that the e-rickshaw already on the road is yours (receipt, deed or affidavit)",
    ),
    "fitness_cert": ("ফিটনেস সনদ", "Fitness certificate"),
    "buet_clearance": ("বুয়েটের ছাড়পত্র", "BUET clearance"),
    "insurance": ("বিমা", "Insurance"),
}
SHIFT_NAMES: dict[str, tuple[str, str]] = {
    Shift.DAY: ("দিন", "Day"),
    Shift.NIGHT: ("রাত", "Night"),
    Shift.FULL: ("পূর্ণ দিন", "Full day"),
}
# Schedule I
DECLARATION = (
    "আমি ঘোষণা করছি যে উপরে প্রদত্ত তথ্য ও নথিপত্র সঠিক। আমি কোনো মিথ্যা তথ্য প্রদান করিনি। "
    "পরবর্তীতে কোনো তথ্য বা নথি মিথ্যা বা ভুল প্রমাণিত হলে আমার বিরুদ্ধে আইনানুগ ব্যবস্থা নেওয়া যাবে।",
    "I declare that the information and documents stated above are correct. I have not submitted "
    "any false information. If any information or document is subsequently proved to be false or "
    "incorrect, lawful action may be taken against me.",
)
MAX_DRIVERS = 2  # one per shift (Rule 6); ``steps.validate_drivers`` refuses a third


def _pair(key: str, words: tuple[str, str]) -> dict[str, str]:
    return {f"{key}_bn": words[0], f"{key}_en": words[1]}


def _messages(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "field": i.get("field", ""),
            "message_bn": i["message_bn"],
            "message_en": i["message_en"],
        }
        for i in items
    ]


_RESAVED = (
    "mode",
    "chassis_master_id",
    "claim_token",
    "manual",
    "vehicle",
    "photos",
    "condition_notes",
)


def _vehicle(block: dict[str, Any]) -> dict[str, Any] | None:
    """The chosen vehicle. Of a chassis from the list only the maker and the model are said."""
    summary = block.get("summary")
    if not summary:
        return None
    info = block.get("chassis_info") or {}
    typed = block.get("manual") or {}
    battery = block.get("applicant_battery") or {}
    maker = typed.get("manufacturer_name_text", "")
    return {
        "chassis_no": summary["chassis_no"],
        "typed": block.get("chassis_source") == "MANUAL",
        "maker_bn": info.get("manufacturer_name_bn") or maker,
        "maker_en": info.get("manufacturer_name_en") or maker,
        "model": info.get("model") or typed.get("model_name_text", ""),
        "battery_serial": battery.get("serial_no", ""),
        "battery_capacity": battery.get("capacity_ah", ""),
        # sent back as it is, with the battery added, to save the step again
        "body": {k: block[k] for k in _RESAVED if block.get(k)},
    }


def _garage(block: dict[str, Any]) -> dict[str, Any] | None:
    chosen = block.get("garage") or {}
    if not chosen.get("summary"):
        return None
    return {"id": chosen["garage_id"], **chosen["summary"]}


def _documents(app: Any, block: dict[str, Any]) -> list[dict[str, Any]]:
    items = block.get("items") or []
    return [
        {
            "key": doc.key,
            **_pair("name", DOCUMENT_NAMES[doc.key]),
            "count": doc.count,
            "required": doc.required,
            "file_ids": [i["file_id"] for i in items if i["key"] == doc.key],
        }
        for doc in documents_of(app)
        if doc.key not in steps.ONLINE_NOT_NEEDED
    ]


def build(app: Any) -> dict[str, Any]:
    results = steps.evaluate(app)
    form = clean_form_data(app.form_data)
    saved = form.get("valid") or {}
    rows = []
    for code, words in STEP_NAMES.items():
        result = results[code]
        seen = code in saved
        rows.append(
            {
                "code": code,
                **_pair("name", words),
                "done": seen and result.valid,
                # what is wrong with a step never opened is only that it is empty
                "errors": _messages(citizen_errors(result.errors)) if seen else [],
                "warnings": _messages(citizen_warnings(result.warnings)) if seen else [],
            }
        )
    todo = [row["code"] for row in rows if not row["done"]]
    invoice = billing.form_invoice(app)
    due = (
        app.state == ApplicationState.DRAFT
        and invoice is not None
        and invoice.status != InvoiceStatus.PAID
    )
    service = labels.pair(labels.TYPE, app.type)
    policy = chassis_policy.read()
    zone = form.get("zone_garage") or {}
    return {
        "id": app.pk,
        "application_no": app.application_no or "",
        "service_bn": service["bn"],
        "service_en": service["en"],
        # the form fee is paid before the form opens (W5.2)
        "bill_id": invoice.pk if due and invoice is not None else None,
        "step": todo[0] if todo else "declaration",
        "steps": rows,
        "owner_errors": _messages(citizen_errors(results["owner"].errors)),
        "sale_code_required": policy.sale_code,
        "manual_allowed": policy.allow_unknown,
        "vehicle": _vehicle(form.get("vehicle") or {}),
        "zone_id": zone.get("op_zone_id"),
        "zone_fixed": bool(zone.get("zone_from_address") or zone.get("zone_from_garage")),
        "zone_name_bn": (zone.get("zone_summary") or {}).get("name_bn", ""),
        "zone_name_en": (zone.get("zone_summary") or {}).get("name_en", ""),
        "garage": _garage(zone),
        "drivers": (form.get("drivers") or {}).get("drivers") or [],
        "max_drivers": MAX_DRIVERS,
        "shifts": [{"code": c, **_pair("label", w)} for c, w in SHIFT_NAMES.items()],
        "documents": _documents(app, form.get("documents") or {}),
        "upload": {
            "max_mb": settings.FILE_MAX_MB,
            "extensions": [*files.ALLOWED_MIME.values(), "jpeg"],
        },
        **_pair("declaration", DECLARATION),
        "can_submit": app.state == ApplicationState.FORM_BOUGHT
        and results["owner"].valid
        and not todo,
    }
