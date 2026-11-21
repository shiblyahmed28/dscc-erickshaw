"""Gates: conditions that must hold before a step can be approved (P3.2).

A policy step lists gate names; ``failed`` runs each registered function on the application. A
later phase registers its own (P3.3 adds ``INSPECTION_PASSED`` and ``FITNESS_COUNTERSIGNED``); a
name nobody registered is refused by the policy validator, so a chain never depends on a gate
that does not exist.
"""

from collections.abc import Callable
from dataclasses import dataclass

from apps.compliance import selectors as compliance

from .enums import Channel, DocStatus, DocType
from .models import Application
from .required_documents import documents_for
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
    """Every uploaded document is VERIFIED and every required scan is present and verified."""
    rows = list(app.documents.all())
    if any(r.file_id and r.status != DocStatus.VERIFIED for r in rows):
        return False
    for spec in documents_for(app.type):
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
    """Paid online (mock until P4.2), or a counter receipt number is on file."""
    fee = (app.form_data or {}).get("form_fee") or {}
    if fee.get("status") == "PAID":
        return True
    return any(
        r.doc_type == DocType.FEE_RECEIPT and r.reference.strip() for r in app.documents.all()
    )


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


register("DOCS_VERIFIED", docs_verified, "GATE_DOCS_VERIFIED")
register("NID_PRESENT", nid_present, "GATE_NID_PRESENT")
register("FEE_PAID", fee_paid, "GATE_FEE_PAID")
register("INSPECTION_PASSED", inspection_passed, "GATE_INSPECTION_PASSED")
register("FITNESS_COUNTERSIGNED", fitness_countersigned, "GATE_FITNESS_COUNTERSIGNED")
