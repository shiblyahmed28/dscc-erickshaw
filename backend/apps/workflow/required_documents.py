"""Documents an application must carry (Rule 4(2) and Schedule I), keyed by application type.

``key`` is what the wizard's document step stores; the pair ``doc_type`` + ``subtype`` is what ends
up on ``workflow_application_document``. ``count`` is how many files are needed. The counter fee
receipt is satisfied by a receipt *number* (a scan is optional); the signed paper form is a scan.
"""

from dataclasses import dataclass
from typing import Any

from .enums import ApplicationType, DocType


@dataclass(frozen=True)
class RequiredDocument:
    key: str
    doc_type: DocType
    subtype: str = ""
    count: int = 1
    required: bool = True
    needs_file: bool = True  # False: a reference (receipt number) is enough


NID_COPY = RequiredDocument("nid_copy", DocType.NID_COPY)
NEW_OWNER_NID_COPY = RequiredDocument("nid_copy", DocType.NID_COPY, required=False)
PHOTO = RequiredDocument("photo", DocType.PHOTO, count=2)
FEE_RECEIPT = RequiredDocument("fee_receipt", DocType.FEE_RECEIPT, needs_file=False)
SIGNED_FORM = RequiredDocument("signed_form", DocType.OTHER, subtype="SIGNED_FORM")
# W5.3: the applicant's signature as an image; it is printed on the Form-1 PDF (Schedule I)
SIGNATURE = RequiredDocument("signature", DocType.OTHER, subtype="SIGNATURE")
FITNESS = RequiredDocument("fitness_cert", DocType.FITNESS_CERT, required=False)
BUET = RequiredDocument("buet_clearance", DocType.BUET_CLEARANCE, required=False)
INSURANCE = RequiredDocument("insurance", DocType.INSURANCE, required=False)

# requests made from an existing registration (P3.5); fees are not billed yet (P4)
CONSENT = RequiredDocument("ownership_consent", DocType.OWNERSHIP_PROOF, subtype="SIGNED_CONSENT")
GD_COPY = RequiredDocument("gd_copy", DocType.OTHER, subtype="GD_COPY", required=False)
OWNER_NAME_FIELDS = ("name_bn", "name_en")
# D4 (W8 audit): needed only when the request changes the owner's name (checked by the gate)
NAME_PROOF = RequiredDocument("name_proof", DocType.OTHER, subtype="NAME_PROOF", required=False)
REQUEST_FEE = RequiredDocument("fee_receipt", DocType.FEE_RECEIPT, required=False, needs_file=False)

# what a message calls each paper of a registration application: (Bangla, English)
NAMES: dict[str, tuple[str, str]] = {
    "nid_copy": ("সত্যায়িত এনআইডি কপি", "attested NID copy"),
    "photo": ("পাসপোর্ট সাইজ ছবি (২টি)", "two passport-size photos"),
    "signature": ("আপনার স্বাক্ষরের ছবি", "picture of your signature"),
    "fee_receipt": ("ফি রশিদ", "fee receipt"),
    "signed_form": ("স্বাক্ষরিত ফরম", "signed form"),
    "fitness_cert": ("ফিটনেস সনদ", "fitness certificate"),
    "buet_clearance": ("বুয়েটের ছাড়পত্র", "BUET clearance"),
    "insurance": ("বিমা", "insurance"),
    "ownership_consent": ("মালিকানা হস্তান্তরের সম্মতিপত্র", "signed consent to the transfer"),
    "gd_copy": ("জিডির কপি", "copy of the general diary"),
    "name_proof": ("নাম পরিবর্তনের প্রমাণ", "proof of the new name"),
    "vehicle_proof": ("গাড়িটি আপনার, তার প্রমাণ", "proof that the vehicle is yours"),
}

_COMMON = (NID_COPY, PHOTO, SIGNATURE, FEE_RECEIPT, SIGNED_FORM, FITNESS, BUET, INSURANCE)
# Rule 4(13): an e-rickshaw already on the road has no sale from an approved model, so the
# applicant shows how it is theirs (X1.4, ADR-X21)
EXISTING_VEHICLE_PROOF = RequiredDocument(
    "vehicle_proof", DocType.OWNERSHIP_PROOF, subtype="EXISTING_VEHICLE"
)

REQUIRED: dict[str, tuple[RequiredDocument, ...]] = {
    ApplicationType.NEW: _COMMON,
    ApplicationType.REGULARISE: (*_COMMON, EXISTING_VEHICLE_PROOF),
    ApplicationType.TRANSFER: (CONSENT, NEW_OWNER_NID_COPY, REQUEST_FEE),
    ApplicationType.DUPLICATE_PLATE: (GD_COPY, REQUEST_FEE),
    ApplicationType.DUPLICATE_BLUE_BOOK: (GD_COPY, REQUEST_FEE),
    ApplicationType.CANCEL: (),
    # W8.1: services after registration
    ApplicationType.OWNER_CHANGE: (NAME_PROOF, REQUEST_FEE),
    ApplicationType.VEHICLE_CHANGE: (REQUEST_FEE,),
    ApplicationType.DRIVER_CHANGE: (NEW_OWNER_NID_COPY, REQUEST_FEE),
}


# X3.2: documents of the licence applications. Which of them are required is a DSCC setting per
# type (``LICENCE_DOCS_<TYPE>``, list of keys); the rest may still be added.
LICENCE_DOCUMENTS: dict[str, RequiredDocument] = {
    d.key: d
    for d in (
        RequiredDocument("nid_copy", DocType.NID_COPY),
        RequiredDocument("photo", DocType.PHOTO),
        RequiredDocument("medical_certificate", DocType.MEDICAL_CERT),
        RequiredDocument("training_certificate", DocType.TRAINING_CERT),
        RequiredDocument("education_certificate", DocType.EDUCATION_CERT),
        RequiredDocument("trade_licence", DocType.TRADE_LICENCE),
        RequiredDocument("company_registration", DocType.COMPANY_REG),
        RequiredDocument("tin_certificate", DocType.TIN_CERT),
        RequiredDocument("premises_deed", DocType.PREMISES_DEED),
        RequiredDocument("fire_safety", DocType.FIRE_SAFETY),
        RequiredDocument("electricity", DocType.ELECTRICITY),
        RequiredDocument("model_specification", DocType.MODEL_SPEC),
        RequiredDocument("buet_clearance", DocType.BUET_CLEARANCE),
    )
}


def _other(key: str, subtype: str) -> RequiredDocument:
    return RequiredDocument(key, DocType.OTHER, subtype=subtype)


# X5.1: papers only a manufacturer application carries (REVISION_X §8.1): the company's, and the
# photos of the four sides of the model
MANUFACTURER_DOCUMENTS: dict[str, RequiredDocument] = {
    d.key: d
    for d in (
        _other("bin_certificate", "BIN_CERT"),
        _other("environment_clearance", "ENVIRONMENT"),
        _other("product_brochure", "BROCHURE"),
        _other("quality_control_plan", "QUALITY_PLAN"),
        _other("battery_takeback", "BATTERY_TAKEBACK"),
        _other("model_photo_front", "MODEL_FRONT"),
        _other("model_photo_back", "MODEL_BACK"),
        _other("model_photo_left", "MODEL_LEFT"),
        _other("model_photo_right", "MODEL_RIGHT"),
    )
}
DRIVER_ONLY_DOCUMENTS = (
    "photo",
    "medical_certificate",
    "training_certificate",
    "education_certificate",
)
# X7.1: the papers only a garage / charging point application carries (REVISION_X §8.4): the four
# photos the officer compares with the site on the visit, and the papers of a charging station
# (the electricity connection, the meter and the Government's approval)
GARAGE_DOCUMENTS: dict[str, RequiredDocument] = {
    d.key: d
    for d in (
        _other("garage_photo_front", "GARAGE_FRONT"),
        _other("garage_photo_inside", "GARAGE_INSIDE"),
        _other("garage_photo_chargers", "GARAGE_CHARGERS"),
        _other("garage_photo_meter", "GARAGE_METER"),
        _other("electricity_meter", "ELECTRICITY_METER"),
        _other("government_approval", "GOVERNMENT_APPROVAL"),
    )
}
# The papers that belong to the **charging station**, not to the garage: they are required only
# when the application asks for a charging point (X7.1; the audit finding F6). The two photos
# of the chargers and of the meter belong here, next to the electricity meter and the
# Government's approval.
CHARGING_ONLY_DOCUMENTS = (
    "garage_photo_chargers",
    "garage_photo_meter",
    "electricity_meter",
    "government_approval",
)
# X18 (B-158): the papers each kind of licence can use. The others are not offered (a driver was
# asked for a trade licence), unless the DSCC setting of the type makes one of them required.
_DRIVER_PAPERS = ("nid_copy", *DRIVER_ONLY_DOCUMENTS)
_BUSINESS_PAPERS = (
    "nid_copy",
    "trade_licence",
    "company_registration",
    "tin_certificate",
    "premises_deed",
    "fire_safety",
    "electricity",
)
PAPERS_OF_KIND: dict[str, tuple[str, ...]] = {
    "LEARNER": _DRIVER_PAPERS,
    "DRIVING": _DRIVER_PAPERS,
    "GARAGE": _BUSINESS_PAPERS,
    "CHARGING": _BUSINESS_PAPERS,
    "MANUFACTURER": (*_BUSINESS_PAPERS, "model_specification", "buet_clearance"),
    "MODEL": ("model_specification", "buet_clearance"),
}
LICENCE_DOC_TYPES = (
    ApplicationType.MANUFACTURER_LICENCE,
    ApplicationType.MODEL_APPROVAL,
    ApplicationType.DRIVING_LICENCE,
    ApplicationType.GARAGE_LICENCE,
    ApplicationType.LICENCE_RENEWAL,
)


def _licence_documents(
    application_type: str, kind: str = "", wants_charging: bool | None = None
) -> tuple[RequiredDocument, ...]:
    from dataclasses import replace

    from apps.core import settings_store

    wanted = set(settings_store.get_value(f"LICENCE_DOCS_{application_type}") or [])
    papers = dict(LICENCE_DOCUMENTS)
    if application_type == ApplicationType.MANUFACTURER_LICENCE:
        # a manufacturer has no use for a driver's papers, and the others none for these
        for key in DRIVER_ONLY_DOCUMENTS:
            papers.pop(key)
        papers.update(MANUFACTURER_DOCUMENTS)
    if application_type == ApplicationType.DRIVING_LICENCE:
        # X6.1: the education and the training certificate become required when their own setting
        # is on (``DL_REQUIRE_EDUCATION`` / ``DL_REQUIRE_TRAINING``)
        if settings_store.get_value("DL_REQUIRE_EDUCATION"):
            wanted.add("education_certificate")
        if settings_store.get_value("DL_REQUIRE_TRAINING"):
            wanted.add("training_certificate")
    if application_type == ApplicationType.GARAGE_LICENCE:
        # X7.1: the garage's own papers join the list; the charging station's are required only
        # when the application asks for a charging point (Rule 11(6)-(7)). Before the form is
        # filled the tick is unknown, so both sets are required (``wants_charging=None``).
        #
        # The prompt's four photos are "front, inside, chargers, meter": the first two show the
        # garage, the last two show the **charging station**, so they follow the charging
        # point's tick exactly like the meter and the Government's approval (the audit finding
        # F6: only the two garage photos were required, so the two charging ones were never
        # asked for).
        papers.update(GARAGE_DOCUMENTS)
        if wants_charging is False:
            for key in CHARGING_ONLY_DOCUMENTS:
                wanted.discard(key)
    if (
        application_type == ApplicationType.LICENCE_RENEWAL
        and kind == "DRIVING"
        # X6.3: a driving licence renewal needs a medical certificate when its own setting is on
        # (``DL_RENEWAL_REQUIRES_MEDICAL``)
        and settings_store.get_value("DL_RENEWAL_REQUIRES_MEDICAL")
    ):
        wanted.add("medical_certificate")
    from .licence_apps import LICENCE_KIND

    # a renewal says its kind; one that does not yet may still use every paper
    useful = PAPERS_OF_KIND.get(kind or LICENCE_KIND.get(application_type, ""))
    if useful is not None:
        papers = {
            key: paper
            for key, paper in papers.items()
            if key in useful or key in wanted or key not in LICENCE_DOCUMENTS
        }
    return tuple(replace(d, required=d.key in wanted) for d in papers.values())


def documents_for(
    application_type: str, kind: str = "", wants_charging: bool | None = None
) -> tuple[RequiredDocument, ...]:
    if application_type in LICENCE_DOC_TYPES:
        return _licence_documents(application_type, kind, wants_charging)
    return REQUIRED.get(application_type, ())


def all_keys() -> dict[tuple[str, str], str]:
    """The key of every paper a licence application can hold, by document type and subtype: a
    paper added before its type stopped being offered keeps its name."""
    papers = (LICENCE_DOCUMENTS, MANUFACTURER_DOCUMENTS, GARAGE_DOCUMENTS)
    return {(str(d.doc_type), d.subtype): d.key for part in papers for d in part.values()}


def kind_of(application: Any) -> str:
    """The licence kind of an application: a renewal says which licence it renews, the other
    licence applications their own type."""
    part = (application.form_data or {}).get("licence") or {}
    kind = str(part.get("kind") or "")
    if kind:
        return kind
    from .licence_apps import LICENCE_KIND

    return str(LICENCE_KIND.get(application.type, ""))


def wants_charging_of(application: Any) -> bool | None:
    """Whether the application asks for a charging point (``None`` before the form is filled).

    X7.1: a garage application may ask for a garage, a charging point or both; the charging
    station's own papers (the meter, the Government's approval) are required only when it does.
    """
    sections = (application.form_data or {}).get("sections") or {}
    if not sections:
        return None
    request = sections.get("request") or {}
    if "wants_charging" not in request:
        return None
    return bool(request.get("wants_charging"))


def documents_of(application: Any) -> tuple[RequiredDocument, ...]:
    """The documents of an application, with the kind a renewal carries and the tick a garage
    application carries."""
    return documents_for(application.type, kind_of(application), wants_charging_of(application))


def by_key(
    application_type: str, key: str, kind: str = "", wants_charging: bool | None = None
) -> RequiredDocument | None:
    return next(
        (d for d in documents_for(application_type, kind, wants_charging) if d.key == key), None
    )
