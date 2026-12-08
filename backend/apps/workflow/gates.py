"""Gates: conditions that must hold before a step can be approved (P3.2).

A policy step lists gate names; ``failed`` runs each registered function on the application. A
later phase registers its own (P3.3 adds ``INSPECTION_PASSED`` and ``FITNESS_COUNTERSIGNED``); a
name nobody registered is refused by the policy validator, so a chain never depends on a gate
that does not exist.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from apps.compliance import selectors as compliance
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration
from apps.geo import licensing_view as geo_licensing
from apps.geo.enums import GarageStatus
from apps.person.models import Person

from . import billing, limits
from .enums import ISSUING_TYPES, ApplicationType, Channel, DocStatus
from .models import Application, ApplicationStep
from .required_documents import NAME_PROOF, OWNER_NAME_FIELDS, documents_of
from .steps import ONLINE_NOT_NEEDED

GateFn = Callable[[Application], bool]


@dataclass(frozen=True)
class Gate:
    name: str
    fn: GateFn
    message_code: str


_registry: dict[str, Gate] = {}


def register(name: str, fn: GateFn, message_code: str) -> None:
    _registry[name] = Gate(name, fn, message_code)


def known() -> list[str]:
    return sorted(_registry)


def is_known(name: str) -> bool:
    return name in _registry


def failed(app: Application, names: list[str]) -> list[Gate]:
    """The gates (by name) that do not hold for ``app`` yet."""
    out: list[Gate] = []
    for name in names:
        gate = _registry.get(name)
        if gate is not None and not gate.fn(app):
            out.append(gate)
    return out


# ------------------------------------------------------------------ built-in gates


def docs_verified(app: Application) -> bool:
    """Every uploaded document is VERIFIED and every required scan is present and verified. A
    rejected file that a newer one of the same kind replaced is history, not a blocker."""
    rows = list(app.documents.all())

    def replaced(row: Any) -> bool:
        return row.status == DocStatus.REJECTED and any(
            other.doc_type == row.doc_type
            and other.subtype == row.subtype
            and other.status != DocStatus.REJECTED
            and other.file_id
            and other.created_at > row.created_at
            for other in rows
        )

    rows = [r for r in rows if not replaced(r)]
    if any(r.file_id and r.status != DocStatus.VERIFIED for r in rows):
        return False
    for spec in documents_of(app):
        if not spec.required or not spec.needs_file:
            continue
        if app.channel == Channel.ONLINE and spec.key in ONLINE_NOT_NEEDED:
            continue
        have = sum(
            1
            for r in rows
            if r.file_id
            and r.doc_type == spec.doc_type
            and r.subtype == spec.subtype
            and r.status == DocStatus.VERIFIED
        )
        if have < spec.count:
            return False
    return True


def fee_paid(app: Application) -> bool:
    """The application-stage invoice is paid (P4.1); no active fee means nothing is due."""
    return billing.fee_cleared(app)


def nid_present(app: Application) -> bool:
    """The applicant's NID has been recorded (it can be added after registration without one)."""
    person = app.applicant_person
    return bool(person is not None and person.has_nid)


def inspection_passed(app: Application) -> bool:
    """A completed PASS inspection of the vehicle is linked to this application."""
    return compliance.passed_inspection(app.vehicle_id, app.pk) is not None


def fitness_countersigned(app: Application) -> bool:
    """The Traffic Division has countersigned a fitness certificate that is still in date."""
    return compliance.application_certificate(app.vehicle_id, app.pk) is not None


def nid_limit_ok(app: Application) -> bool:
    """Final approval of NEW/REGULARISE: refused only when the rule mode is BLOCK and one more
    registration would pass the limit (WARN is allowed, with the approver's acknowledgement)."""
    person = app.applicant_person
    if person is None or not person.has_nid:
        return True
    return not limits.check_nid(person, exclude_application=app).blocks


def quota_available(app: Application) -> bool:
    """The zone still has room (no quota set means no limit)."""
    from . import zones

    zone = zones.zone_of(app)  # the zone issuance will use (ZONE_SOURCE), not only the form's
    if zone is None:
        return True
    return not limits.check_quota(zone, exclude_application=app).full


def handed_over(app: Application) -> bool:
    """W7.2: the COLLECTION step ends with the OTP handover, never with a click."""
    from . import handover

    return handover.delivered(app)


def _registration_of(app: Application) -> Registration | None:
    if not app.registration_id:
        return None
    return Registration.objects.filter(pk=str(app.registration_id)).first()


def registration_live(app: Application) -> bool:
    """A request on a registration needs it still active (or suspended) when it is approved."""
    reg = _registration_of(app)
    return reg is None or reg.status in LIVE_REGISTRATION_STATUSES


def request_owner_unchanged(app: Application) -> bool:
    """A service request is the owner's of the day it was made: it is never applied to the
    records of whoever owns the vehicle later."""
    reg = _registration_of(app)
    return reg is None or str(reg.owner_person_id) == str(app.applicant_person_id)


def transfer_allowed(app: Application) -> bool:
    """What the transfer effect checks, asked before the approval: an approved transfer that
    then failed could be neither finished nor rejected."""
    reg = _registration_of(app)
    new_owner_id = (app.form_data or {}).get("request", {}).get("new_owner_id")
    new_owner = Person.objects.filter(pk=new_owner_id).first() if new_owner_id else None
    if reg is None or new_owner is None or str(reg.owner_person_id) == str(new_owner.pk):
        return False
    if not new_owner.has_nid:
        return True
    return not limits.check_nid(new_owner, exclude_application=app, registered_only=True).blocks


def name_proof_verified(app: Application) -> bool:
    """D4: a change of the owner's name needs its proof, marked verified by the officer."""
    asked = (app.form_data or {}).get("request", {})
    if not set(OWNER_NAME_FIELDS) & asked.keys():
        return True
    return any(
        r.file_id and r.subtype == NAME_PROOF.subtype and r.status == DocStatus.VERIFIED
        for r in app.documents.all()
    )


def garage_approved(app: Application) -> bool:
    """The vehicle's garage may still take it: approved (X1.2), in use and holding a live licence
    (X7.3; X10.3 audit: a licence suspended, cancelled or ended while the application waited did
    not stop the approval or the issue)."""
    link = fleet_selectors.current_garage(app.vehicle) if app.vehicle else None
    if link is None:
        return False
    garage = link.garage
    return (
        garage.status == GarageStatus.APPROVED
        and garage.is_active
        and geo_licensing.is_licensed(garage)
    )


def implicit_gates(app: Application, step: ApplicationStep | None = None) -> list[str]:
    """Gates a step always has, whatever its policy step lists: they also hold for applications
    opened before the rule, and an edit of the policy cannot remove them."""
    names = list(_REQUEST_GATES.get(app.type, ()))
    if step and step.code == "SITE_VISIT" and app.type == ApplicationType.GARAGE_LICENCE:
        names += ["VISIT_DONE", "CHECKLISTS_PASSED"]  # the visit comes first (ADR-X88)
    if step is not None and step.is_final and app.type in ISSUING_TYPES:
        names.append("GARAGE_APPROVED")
    return names


_ON_REGISTRATION = ("REGISTRATION_LIVE",)
_SERVICE = (*_ON_REGISTRATION, "FEE_PAID", "REQUEST_OWNER_UNCHANGED")
_REQUEST_GATES: dict[str, tuple[str, ...]] = {
    ApplicationType.OWNER_CHANGE: (*_SERVICE, "NAME_PROOF_VERIFIED"),
    ApplicationType.VEHICLE_CHANGE: _SERVICE,
    ApplicationType.DRIVER_CHANGE: _SERVICE,
    ApplicationType.TRANSFER: (*_ON_REGISTRATION, "FEE_PAID", "TRANSFER_ALLOWED"),
    ApplicationType.DUPLICATE_PLATE: _ON_REGISTRATION,
    ApplicationType.DUPLICATE_BLUE_BOOK: _ON_REGISTRATION,
    ApplicationType.CANCEL: _ON_REGISTRATION,
}


register("REGISTRATION_LIVE", registration_live, "GATE_REGISTRATION_LIVE")
register("REQUEST_OWNER_UNCHANGED", request_owner_unchanged, "GATE_REQUEST_OWNER_UNCHANGED")
register("TRANSFER_ALLOWED", transfer_allowed, "GATE_TRANSFER_ALLOWED")
register("NAME_PROOF_VERIFIED", name_proof_verified, "GATE_NAME_PROOF_VERIFIED")
register("DOCS_VERIFIED", docs_verified, "GATE_DOCS_VERIFIED")
register("NID_PRESENT", nid_present, "GATE_NID_PRESENT")
register("FEE_PAID", fee_paid, "GATE_FEE_PAID")
register("INSPECTION_PASSED", inspection_passed, "GATE_INSPECTION_PASSED")
register("FITNESS_COUNTERSIGNED", fitness_countersigned, "GATE_FITNESS_COUNTERSIGNED")
register("NID_LIMIT_OK", nid_limit_ok, "GATE_NID_LIMIT_OK")
register("QUOTA_AVAILABLE", quota_available, "GATE_QUOTA_AVAILABLE")
register("HANDED_OVER", handed_over, "GATE_HANDED_OVER")
register("GARAGE_APPROVED", garage_approved, "GATE_GARAGE_APPROVED")
