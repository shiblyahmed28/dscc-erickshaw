"""Documents an application must carry (Rule 4(2) and Schedule I), keyed by application type.

``key`` is what the wizard's document step stores; the pair ``doc_type`` + ``subtype`` is what ends
up on ``workflow_application_document``. ``count`` is how many files are needed. The counter fee
receipt is satisfied by a receipt *number* (a scan is optional); the signed paper form is a scan.
"""

from dataclasses import dataclass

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


def documents_for(application_type: str) -> tuple[RequiredDocument, ...]:
    return REQUIRED.get(application_type, ())


def by_key(application_type: str, key: str) -> RequiredDocument | None:
    return next((d for d in documents_for(application_type) if d.key == key), None)
