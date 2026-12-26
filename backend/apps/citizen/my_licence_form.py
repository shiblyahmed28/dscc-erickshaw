"""``/citizen/my-licence-forms/{id}/`` (M4.2): a driving or garage licence form as the mobile app
draws it: the parts the applicant must fill, each field with its name, kind, choices and value,
and the papers wanted.

One screen of the app draws any of these forms, so a field added here reaches the phone without a
new version of the app. The form is saved with the web's own calls
(``/citizen/licence-applications/{id}/form/``, ``…/documents/``, ``…/submit/``); the rules stay in
``driving.application_form`` and ``garage.application_form``."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, cast

from django.conf import settings
from rest_framework import serializers as s

from apps.core import files
from apps.core.exceptions import BusinessRuleError
from apps.driving import application_form as driving_form
from apps.driving import services as driving_services
from apps.finance.enums import InvoiceStatus
from apps.garage import application_form as garage_form
from apps.garage.enums import ChargerType, OwnershipBasis
from apps.notify import labels
from apps.workflow import licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, DocStatus
from apps.workflow.required_documents import documents_of
from apps.workflow.serializers import clean_form_data

# the web form's own words (``driving.json``, ``garage.json`` and ``licences.json`` of the portal)
_DRIVING_WORDS: dict[str, tuple[str, str]] = {
    "name_bn": ("নাম (বাংলা)", "Name (Bangla)"),
    "name_en": ("নাম (ইংরেজি)", "Name (English)"),
    "father_name": ("পিতার নাম", "Father's name"),
    "mother_name": ("মাতার নাম", "Mother's name"),
    "mobile": ("মোবাইল", "Mobile"),
    "email": ("ইমেইল", "Email"),
    "blood_group": ("রক্তের গ্রুপ", "Blood group"),
    "address": ("ঠিকানা", "Address"),
    "ward": ("ওয়ার্ড", "Ward"),
    "thana": ("থানা", "Thana"),
    "district": ("জেলা", "District"),
    "post_code": ("পোস্ট কোড", "Post code"),
}
_GARAGE_WORDS: dict[str, tuple[str, str]] = {
    "wants_garage": ("আমি গ্যারেজ লাইসেন্সের আবেদন করছি", "I apply for a garage licence"),
    "wants_charging": (
        "আমি চার্জিং পয়েন্ট লাইসেন্সের আবেদন করছি",
        "I apply for a charging point licence",
    ),
    "ownership": ("প্রতিষ্ঠানের মালিকানা", "How you hold the premises"),
    "ownership_document_no": ("মালিকানার নথির নম্বর", "The document number"),
    "name_bn": ("প্রতিষ্ঠানের নাম (বাংলা)", "Name of the premises (Bangla)"),
    "name_en": ("প্রতিষ্ঠানের নাম (ইংরেজি)", "Name of the premises (English)"),
    "address": ("ঠিকানা", "Address"),
    "area": ("এলাকা", "Area"),
    "address_line": ("ঠিকানার বিবরণ", "Address line"),
    "capacity": ("কতটি ই-রিকশা রাখা যায়", "How many e-rickshaws it holds"),
    "trade_licence_no": ("ট্রেড লাইসেন্সের নম্বর", "Trade licence number"),
    "charger_count": ("কতটি চার্জার", "How many chargers"),
    "charger_power_kw": ("প্রতিটি চার্জারের ক্ষমতা (কিলোওয়াট)", "Power of each charger (kW)"),
    "charger_type": ("চার্জারের ধরন", "The charger type"),
    "has_electricity_connection": ("বৈধ বিদ্যুৎ সংযোগ আছে", "It has a legal electricity connection"),
    "electricity_meter_no": ("বিদ্যুৎ মিটারের নম্বর", "The electricity meter number"),
    "electricity_provider": ("বিদ্যুৎ সরবরাহকারী", "The electricity provider"),
    "uses_solar": ("সৌর বিদ্যুৎ ব্যবহার করে", "It uses solar power"),
    "has_net_metering": ("নেট মিটারিং আছে", "It has net metering"),
    "government_approval_no": ("সরকারি অনুমোদনের নম্বর", "The Government approval number"),
    "has_fire_extinguishers": ("অগ্নিনির্বাপক আছে", "It has fire extinguishers"),
    "fire_extinguisher_count": ("কতটি অগ্নিনির্বাপক", "How many fire extinguishers"),
    "has_emergency_exit": ("জরুরি প্রস্থান আছে", "It has an emergency exit"),
    "battery_storage_arrangement": ("ব্যাটারি কীভাবে রাখা হয়", "How the batteries are stored"),
    "battery_disposal_arrangement": (
        "ব্যাটারি কীভাবে ফেলে দেওয়া হয়",
        "How the batteries are disposed of",
    ),
}
DOCUMENT_NAMES: dict[str, tuple[str, str]] = {
    "nid_copy": ("এনআইডির কপি", "NID copy"),
    "photo": ("ছবি", "Photo"),
    "medical_certificate": ("মেডিকেল সনদ", "Medical certificate"),
    "training_certificate": ("প্রশিক্ষণ সনদ", "Training certificate"),
    "education_certificate": ("শিক্ষাগত সনদ", "Education certificate"),
    "trade_licence": ("ট্রেড লাইসেন্স", "Trade licence"),
    "company_registration": ("কোম্পানি নিবন্ধন", "Company registration"),
    "tin_certificate": ("টিআইএন সনদ", "TIN certificate"),
    "premises_deed": ("মালিকানা বা ভাড়ার দলিল", "Ownership or rent deed"),
    "fire_safety": ("অগ্নি নিরাপত্তা ছাড়পত্র", "Fire safety clearance"),
    "electricity": ("বিদ্যুৎ সংযোগের কাগজ", "Electricity connection papers"),
    "buet_clearance": ("বুয়েট ছাড়পত্র", "BUET clearance"),
    "garage_photo_front": ("গ্যারেজের সামনের ছবি", "Garage photo: front"),
    "garage_photo_inside": ("গ্যারেজের ভিতরের ছবি", "Garage photo: inside"),
    "garage_photo_chargers": ("চার্জারের ছবি", "Photo of the chargers"),
    "garage_photo_meter": ("মিটারের ছবি", "Photo of the meter"),
    "electricity_meter": ("বিদ্যুৎ মিটারের কপি", "Copy of the electricity meter papers"),
    "government_approval": ("সরকারি অনুমোদন", "Government approval"),
    # a company fills its form on the portal; the app shows the papers it added
    "model_specification": ("মডেলের বিবরণ", "Model specification"),
    "bin_certificate": ("বিআইএন সনদ", "BIN certificate"),
    "environment_clearance": ("পরিবেশ ছাড়পত্র", "Environment clearance"),
    "product_brochure": ("পণ্যের ব্রোশিওর", "Product brochure"),
    "quality_control_plan": ("মান নিয়ন্ত্রণ পরিকল্পনা", "Quality control plan"),
    "battery_takeback": ("ব্যাটারি ফেরত নেওয়ার ব্যবস্থা", "Battery take-back arrangement"),
    "model_photo_front": ("মডেলের ছবি: সামনে", "Model photo: front"),
    "model_photo_back": ("মডেলের ছবি: পেছনে", "Model photo: back"),
    "model_photo_left": ("মডেলের ছবি: বাম পাশ", "Model photo: left side"),
    "model_photo_right": ("মডেলের ছবি: ডান পাশ", "Model photo: right side"),
}

_CHOICES: dict[str, list[tuple[str, tuple[str, str]]]] = {
    "blood_group": [
        (g, (g, g))
        for g in cast(s.ChoiceField, driving_form.PersonalSection().fields["blood_group"]).choices
    ],
    "ownership": [
        (OwnershipBasis.OWN, ("নিজের", "Own")),
        (OwnershipBasis.RENT, ("ভাড়া", "Rented")),
    ],
    "charger_type": [
        (ChargerType.AC, ("এসি চার্জার", "AC charger")),
        (ChargerType.DC, ("ডিসি চার্জার", "DC charger")),
        (ChargerType.AC_DC, ("এসি ও ডিসি চার্জার", "AC and DC charger")),
    ],
}
LOCATION = "location"  # one field on the phone, ``lat`` and ``lon`` in the form
_LOCATION_NAME = ("জায়গাটির অবস্থান", "Where the place is")


@dataclass(frozen=True)
class Field:
    """``kind``: text, long, tel, email, number, decimal, choice, tick or location."""

    code: str
    kind: str = "text"
    optional: bool = False
    required_with: str = ""  # wanted only when this tick of the same part is on


@dataclass(frozen=True)
class Part:
    code: str
    name: tuple[str, str]
    fields: tuple[Field, ...]
    help: tuple[str, str] = ("", "")


@dataclass(frozen=True)
class Form:
    parts: tuple[Part, ...]
    words: dict[str, tuple[str, str]]
    check: Callable[[str, dict[str, Any]], Any]
    asked: Callable[[dict[str, Any]], tuple[str, ...]]
    blockers: Callable[[Any], None] = field(default=lambda app: None)


def _garage_parts(sections: dict[str, Any]) -> tuple[str, ...]:
    """What to apply for comes first; the rest follows its ticks."""
    return ("request", *garage_form.sections_asked_for(sections))


FORMS: dict[str, Form] = {
    ApplicationType.DRIVING_LICENCE: Form(
        parts=(
            Part(
                "personal",
                ("ব্যক্তিগত তথ্য", "Personal details"),
                (
                    Field("name_bn"),
                    Field("name_en"),
                    Field("father_name"),
                    Field("mother_name"),
                    Field("mobile", "tel"),
                    Field("email", "email", optional=True),
                    Field("blood_group", "choice"),
                ),
            ),
            Part(
                "address",
                ("ঠিকানা", "Address"),
                (
                    Field("address", "long"),
                    Field("ward"),
                    Field("thana"),
                    Field("district"),
                    Field("post_code", "tel"),
                ),
            ),
        ),
        words=_DRIVING_WORDS,
        check=lambda code, data: driving_form._CLEANERS[code](data, complete=True),
        asked=lambda sections: driving_form.SECTIONS,
        blockers=driving_services.assert_eligible,
    ),
    ApplicationType.GARAGE_LICENCE: Form(
        parts=(
            Part(
                "request",
                ("যা আবেদন করছেন", "What you apply for"),
                (
                    Field("wants_garage", "tick"),
                    Field("wants_charging", "tick"),
                    Field("ownership", "choice"),
                    Field("ownership_document_no"),
                ),
                (
                    "গ্যারেজ, চার্জিং পয়েন্ট, বা দুটোই টিক দিন। বাকি ফরম আপনার টিক অনুসরণ করবে।",
                    "Tick a garage, a charging point, or both. The rest of the form follows it.",
                ),
            ),
            Part(
                "premises",
                ("প্রতিষ্ঠান", "The premises"),
                (
                    Field("name_bn"),
                    Field("name_en"),
                    Field(LOCATION, LOCATION),
                    Field("address", "long"),
                    Field("area", optional=True),
                    Field("address_line", optional=True),
                ),
                (
                    "প্রতিষ্ঠানে দাঁড়িয়ে অবস্থান নিন। পরিদর্শক মানচিত্রে তা মিলিয়ে দেখবেন।",
                    "Take the location while you are at the place. The inspector checks it on the "
                    "map.",
                ),
            ),
            Part(
                "garage",
                ("গ্যারেজ", "The garage"),
                (Field("capacity", "number"), Field("trade_licence_no")),
            ),
            Part(
                "charging",
                ("চার্জিং পয়েন্ট", "The charging point"),
                (
                    Field("charger_count", "number"),
                    Field("charger_power_kw", "decimal"),
                    Field("charger_type", "choice"),
                    Field("has_electricity_connection", "tick"),
                    Field("electricity_meter_no", required_with="has_electricity_connection"),
                    Field("electricity_provider", required_with="has_electricity_connection"),
                    Field("uses_solar", "tick"),
                    Field("has_net_metering", "tick"),
                    Field("government_approval_no", optional=True),
                ),
            ),
            Part(
                "safety",
                ("অগ্নি নিরাপত্তা ও ব্যাটারি", "Fire safety and batteries"),
                (
                    Field("has_fire_extinguishers", "tick"),
                    Field("fire_extinguisher_count", "number", optional=True),
                    Field("has_emergency_exit", "tick"),
                    Field("battery_storage_arrangement", "long"),
                    Field("battery_disposal_arrangement", "long"),
                ),
            ),
        ),
        words=_GARAGE_WORDS,
        check=lambda code, data: garage_form._CLEANERS[code](data, complete=True),
        asked=_garage_parts,
    ),
}


def _pair(key: str, words: tuple[str, str]) -> dict[str, str]:
    return {f"{key}_bn": words[0], f"{key}_en": words[1]}


def _known(app: Any) -> dict[str, dict[str, Any]]:
    """What the profile already says, offered in a part that was never saved."""
    person = app.applicant_person
    if app.type != ApplicationType.DRIVING_LICENCE or person is None:
        return {}
    known = {
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "father_name": person.father_name,
        "mother_name": person.mother_name,
        "mobile": person.mobile,
        "email": person.email,
    }
    return {
        "personal": {k: v for k, v in known.items() if v},
        "address": {"address": person.present_address} if person.present_address else {},
    }


def _value(item: Field, data: dict[str, Any]) -> Any:
    if item.kind == "tick":
        return bool(data.get(item.code))
    if item.kind == LOCATION:
        if data.get("lat") is None or data.get("lon") is None:
            return None
        return {
            "lat": data["lat"],
            "lon": data["lon"],
            **_pair("ward", (data.get("ward_name_bn") or "", data.get("ward_name_en") or "")),
        }
    value = data.get(item.code)
    return "" if value is None else str(value)


def _field(item: Field, form: Form, data: dict[str, Any]) -> dict[str, Any]:
    words = _LOCATION_NAME if item.kind == LOCATION else form.words[item.code]
    return {
        "code": item.code,
        **_pair("label", words),
        "kind": item.kind,
        "optional": item.optional,
        "required_with": item.required_with,
        "options": [{"code": c, **_pair("label", w)} for c, w in _CHOICES.get(item.code, [])],
        "value": _value(item, data),
    }


def _done(form: Form, code: str, saved: dict[str, Any]) -> bool:
    if not saved.get(code):
        return False
    try:
        form.check(code, saved[code])
    except BusinessRuleError:
        return False
    return True


def _documents(app: Any) -> list[dict[str, Any]]:
    missing = set(licence_apps.missing_documents(app))
    held = list(app.documents.filter(file__isnull=False).order_by("created_at", "id"))
    out = []
    for doc in documents_of(app):
        mine = [
            d
            for d in held
            if d.doc_type == doc.doc_type and (not doc.subtype or d.subtype == doc.subtype)
        ]
        refused = [d for d in mine if d.status == DocStatus.REJECTED]
        out.append(
            {
                "key": doc.key,
                **_pair("name", DOCUMENT_NAMES.get(doc.key, (doc.key, doc.key))),
                "count": doc.count,
                "required": doc.required,
                "missing": doc.key in missing,
                "file_ids": [d.file_id for d in mine if d.status != DocStatus.REJECTED],
                "remarks": refused[-1].remarks if refused and doc.key in missing else "",
            }
        )
    return out


def has_form(app: Any) -> bool:
    """The form is drawn in the app: a driving or garage application still to fill or correct."""
    return app.type in FORMS and app.state in (
        ApplicationState.APP_FEE_DUE,
        *licence_apps.EDITABLE,
    )


def build(app: Any) -> dict[str, Any]:
    form = FORMS[app.type]
    saved = clean_form_data(app.form_data or {}).get("sections") or {}
    known = _known(app)
    asked = form.asked(saved)
    due = (
        app.invoices.filter(status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL))
        .order_by("created_at")
        .first()
        if app.state == ApplicationState.APP_FEE_DUE
        else None
    )
    problem = None
    try:
        form.blockers(app)
    except BusinessRuleError as exc:
        problem = {"message_bn": exc.message_bn, "message_en": exc.message_en}
    sections = []
    for part in form.parts:
        if part.code not in asked:
            continue
        data = saved.get(part.code) or known.get(part.code, {})
        sections.append(
            {
                "code": part.code,
                **_pair("name", part.name),
                **_pair("help", part.help),
                "done": _done(form, part.code, saved),
                "inputs": [_field(f, form, data) for f in part.fields],
            }
        )
    documents = _documents(app)
    service = labels.pair(labels.TYPE, app.type)
    return {
        "id": app.pk,
        "application_no": app.application_no or "",
        "service_bn": service["bn"],
        "service_en": service["en"],
        "bill_id": due.pk if due else None,
        "problem": problem,
        "sections": sections,
        "documents": documents,
        "upload": {
            "max_mb": settings.FILE_MAX_MB,
            "extensions": [*files.ALLOWED_MIME.values(), "jpeg"],
        },
        "can_submit": app.state in licence_apps.EDITABLE
        and problem is None
        and all(s["done"] for s in sections)
        and not any(d["missing"] for d in documents),
    }
