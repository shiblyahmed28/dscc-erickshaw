"""The garage and charging point licence module's own rules (X7.1).

What the application must carry, what the officer sees and what the applicant is told. The
licences themselves (the site visit, the checklist, the CRO's decision and the licences) are
X7.2; this sub-phase builds the application, the verification and the limits.
"""

from typing import Any

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.workflow.enums import Flag

from . import enums

# the per-NID limit kinds the application counts against (X7.1: GARAGE **and/or** CHARGING)
LIMIT_KINDS = enums.LIMIT_KINDS
# the flag a garage or charging point over its limit leaves on the application
OVER_LIMIT_FLAG = Flag.OVER_NID_LIMIT


def limit_kinds_of(sections: dict[str, Any]) -> list[str]:
    """The per-NID limit kinds this application counts against: the garage kind when the garage
    is ticked, the charging kind when the charging point is (REVISION_X §6, §8.4)."""
    from .application_form import wanted_of

    wants = wanted_of(sections)
    out: list[str] = []
    if wants["wants_garage"]:
        out.append(enums.KIND_GARAGE)
    if wants["wants_charging"]:
        out.append(enums.KIND_CHARGING)
    return out


def limit_limit(kind: str) -> tuple[int, str]:
    """(limit, mode) of a limit kind, read now (the ``NID_LIMIT_<KIND>`` settings)."""
    from apps.person.nid_limits import limit_of

    return limit_of(kind)


def check_limits(application: Any) -> list[str]:
    """Whether the applicant is over the limit of either kind: the kinds are read at use time and
    the answer is a list of the kinds that are over (the refusal itself is the engine's)."""
    person = getattr(application, "applicant_person", None)
    if person is None:
        return []
    from apps.person.nid_limits import NidLimitService

    sections = (application.form_data or {}).get("sections") or {}
    over: list[str] = []
    for kind in limit_kinds_of(sections):
        result = NidLimitService.check(person, kind, exclude_application=application.pk)
        if result.exceeds:
            over.append(kind)
    return over


def required_document_keys(wants_charging: bool | None = None) -> list[str]:
    """The document keys the applicant must carry: the ones the DSCC setting names for this
    type. The charging station's own papers are required only when the charging point is
    ticked (``None``: before the form is filled, both sets are required)."""
    from apps.workflow import required_documents

    papers = required_documents.documents_for(enums.TYPE, wants_charging=wants_charging)
    return sorted(d.key for d in papers if d.required)


def missing_documents(application: Any) -> list[str]:
    """The document keys the applicant still has to attach."""
    from apps.workflow import licence_apps

    return licence_apps.missing_documents(application)


def form_options() -> Any:
    """What the garage form offers: the charger types, the ownership bases, the papers the
    settings ask for and the sections each tick asks for. Nothing about any person."""
    from apps.workflow import required_documents

    from .application_form import SECTIONS, SECTIONS_OF_WANTS

    papers = required_documents.documents_for(enums.TYPE)
    data = {
        "charger_types": [str(code) for code, _ in enums.ChargerType.choices],
        "ownership_bases": [str(code) for code, _ in enums.OwnershipBasis.choices],
        "required_documents": sorted(d.key for d in papers if d.required),
        "optional_documents": sorted(d.key for d in papers if not d.required),
        # the papers each tick adds (X7.1: the charging station's own)
        "documents_of_wants": {
            "wants_garage": _documents_for(False),
            "wants_charging": _documents_for(True),
        },
        "sections": list(SECTIONS),
        "sections_of_wants": {key: list(names) for key, names in SECTIONS_OF_WANTS.items()},
        "limits": {kind: _limit_summary(kind) for kind in LIMIT_KINDS},
    }
    from .serializers import GarageFormOptionsSerializer

    # the serializer is the **shape** of the answer: it validates the values and renders them
    return GarageFormOptionsSerializer(data).data  # type: ignore[arg-type]


def _documents_for(wants_charging: bool) -> list[str]:
    """The papers required when the charging point is (or is not) ticked."""
    return required_document_keys(wants_charging)


def _limit_summary(kind: str) -> dict[str, Any]:
    """The limit of a kind and its mode, read now (the settings, not a hard-coded number)."""
    limit, mode = limit_limit(kind)
    return {"kind": kind, "limit": limit, "mode": mode}


def verification_summary(app: Any) -> dict[str, Any]:
    """What the verification officer reads on the screen: the applicant in full (ADR-X01, no
    masking), the form, the documents and the NID check. Nothing is masked, and nothing of
    another person's is here."""
    from apps.person.models import NidCheck

    person = getattr(app, "applicant_person", None)
    sections = (app.form_data or {}).get("sections") or {}
    check = (
        NidCheck.objects.filter(application_id=app.pk).order_by("-checked_at").first()
        if app.pk
        else None
    )
    documents = [
        {
            "id": str(doc.pk),
            "doc_type": doc.doc_type,
            "subtype": doc.subtype,
            "status": doc.status,
            "name": doc.file.original_name if doc.file_id else "",
        }
        for doc in app.documents.select_related("file").order_by("created_at")
    ]
    return {
        "applicant": {
            "name_bn": person.name_bn if person else "",
            "name_en": person.name_en if person else "",
            "mobile": person.mobile if person else "",
            "email": person.email if person else "",
            "nid": _nid_of(person),
            "date_of_birth": person.date_of_birth.isoformat()
            if person and person.date_of_birth
            else "",
        },
        "wants": {
            "garage": bool((sections.get("request") or {}).get("wants_garage")),
            "charging": bool((sections.get("request") or {}).get("wants_charging")),
        },
        "form": sections,
        "documents": documents,
        "nid_check": {
            "result": check.result if check else "",
            "matched": list(check.matched) if check else [],
            "mismatched": list(check.mismatched) if check else [],
            "checked_at": check.checked_at.isoformat() if check and check.checked_at else "",
        },
        "missing_documents": missing_documents(app),
        "flags": list(app.flags or []),
    }


def _nid_of(person: Any) -> str:
    """The NID in full (no masking, ADR-X01); '' when the person has none."""
    from apps.core import pii

    if person is None or not person.has_nid:
        return ""
    return pii.plain_nid(person)


# ------------------------------------------------------------------ the counter


def applicant_from_counter(*, actor: Any, data: dict[str, Any], request: Any = None) -> Any:
    """The person who applies at the counter: the one the NID names, or a new registration.

    The NID is looked up through its keyed hash and never travels in a URL. A person who is
    already registered is used as they are; the officer's typed details do not overwrite what
    the register already holds.
    """
    from django.db import transaction

    from apps.person import selectors as person_selectors
    from apps.person import services as person_services

    nid = str(data.get("nid") or "").strip()
    person = person_selectors.lookup_by_nid(nid) if nid else None
    if person is not None:
        return person
    with transaction.atomic():
        return person_services.create_person(
            actor=actor,
            nid=nid or None,
            name_bn=data.get("name_bn", ""),
            name_en=data.get("name_en", ""),
            father_name=data.get("father_name", ""),
            mother_name=data.get("mother_name", ""),
            date_of_birth=data.get("date_of_birth"),
            mobile=data.get("mobile", ""),
            email=data.get("email", ""),
            request=request,
        )


def assert_licence_kinds(sections: dict[str, Any]) -> None:
    """The application must ask for at least one licence kind (a garage, a charging point, or
    both). It is the first thing the form checks, so the refusal is one line."""
    from .application_form import wanted_of

    wants = wanted_of(sections)
    if not (wants["wants_garage"] or wants["wants_charging"]):
        raise BusinessRuleError.from_code("GAR_NO_LICENCE_KIND_REQUESTED")


def capacity_of(sections: dict[str, Any]) -> int:
    """The capacity the applicant declares for the garage (0 when there is no garage)."""
    garage = sections.get("garage") or {}
    try:
        return int(garage.get("capacity") or 0)
    except TypeError, ValueError:
        return 0


def setting(name: str, default: Any = None) -> Any:
    """A setting of the module, read at use time."""
    return settings_store.get_value(name, default=default)
