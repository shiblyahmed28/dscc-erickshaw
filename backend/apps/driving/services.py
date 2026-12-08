"""The driving licence module's own rules (X6.1): the learner permit application.

The age check, the documents the settings ask for, the learner permit itself and what the
verification officer sees. The permit is a ``licensing.Licence`` of the kind ``LEARNER``
(``licensing.services.issue``); this module only says what the application must carry and
whether the applicant may have it.
"""

from typing import Any

from django.utils import timezone

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.workflow.enums import Flag

# the settings of the module (REVISION_X §8.3); every one of them is read at use time
MIN_AGE_SETTING = "DL_MIN_AGE"
REQUIRE_EDUCATION_SETTING = "DL_REQUIRE_EDUCATION"
REQUIRE_TRAINING_SETTING = "DL_REQUIRE_TRAINING"


def minimum_age() -> int:
    """The least age a driving licence applicant may have (the ``DL_MIN_AGE`` setting)."""
    return int(settings_store.get_value(MIN_AGE_SETTING))


def age_of(person: Any, on: Any = None) -> int:
    """The applicant's age in completed years (``Person.date_of_birth``, never the NID digits)."""
    if person is None or person.date_of_birth is None:
        return 0
    return person.age_on(on or timezone.localdate())


def too_young(application: Any) -> bool:
    """Whether the applicant is below the minimum age (the ``DL_MIN_AGE`` setting)."""
    person = getattr(application, "applicant_person", None)
    if person is None:
        return False
    return age_of(person) < minimum_age()


def assert_eligible(application: Any) -> None:
    """The applicant must be old enough (the ``DL_MIN_AGE`` setting). The refusal is one line
    and says nothing else about the person."""
    assert_person_eligible(getattr(application, "applicant_person", None))


def assert_person_eligible(person: Any) -> None:
    """The age check on the person, at the creation as at the submit (XR-2)."""
    if person is None:
        return
    minimum = minimum_age()
    if age_of(person) < minimum:
        raise BusinessRuleError.from_code("DL_TOO_YOUNG", min_age=minimum)


def required_document_keys() -> list[str]:
    """The document keys the applicant must carry: the ones the DSCC setting names for this
    type, plus the education and training certificates when their own settings are on
    (REVISION_X §8.3)."""
    from apps.workflow import required_documents

    return sorted(d.key for d in required_documents.documents_for("DRIVING_LICENCE") if d.required)


def missing_documents(application: Any) -> list[str]:
    """The document keys the applicant still has to attach."""
    from apps.workflow import licence_apps

    return licence_apps.missing_documents(application)


def learner_permit_photo(application: Any) -> Any:
    """The photo the permit carries: the applicant's own photo document, if they sent one. The
    permit PDF reads the person's newest photo itself (``person.services.photo_data_uri``);
    this is what the officer's screen shows."""
    from apps.person.enums import DocumentStatus, DocumentType
    from apps.person.models import PersonDocument

    person = getattr(application, "applicant_person", None)
    if person is None:
        return None
    doc = (
        PersonDocument.objects.filter(person=person, doc_type=DocumentType.PHOTO)
        .exclude(status=DocumentStatus.REJECTED)
        .select_related("file")
        .order_by("-created_at")
        .first()
    )
    return doc.file if doc is not None else None


def verification_summary(app: Any) -> dict[str, Any]:
    """What the verification officer reads on the screen: the applicant in full (ADR-X01, no
    masking), the documents and the NID check. Nothing is masked, and nothing of another
    person's is here."""
    from apps.person.models import NidCheck

    person = getattr(app, "applicant_person", None)
    sections = (app.form_data or {}).get("sections") or {}
    personal = sections.get("personal") or {}
    address = sections.get("address") or {}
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
            "age": age_of(person),
        },
        "form": {"personal": personal, "address": address},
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


# ------------------------------------------------------------------ the form and the counter


def form_options() -> Any:
    """What the driving form offers: the blood groups, the papers the settings ask for and the
    minimum age. Nothing about any person.

    The blood groups come from the register's own list (``person.enums.BloodGroup``), so the
    form and the register never drift apart.
    """
    from apps.person.enums import BloodGroup
    from apps.workflow import required_documents

    papers = required_documents.documents_for("DRIVING_LICENCE")
    data = {
        "blood_groups": [str(code) for code, _ in BloodGroup.choices],
        "required_documents": sorted(d.key for d in papers if d.required),
        "optional_documents": sorted(d.key for d in papers if not d.required),
        "minimum_age": minimum_age(),
        "sections": ["personal", "address"],
    }
    from .serializers import DrivingFormOptionsSerializer

    # the serializer is the **shape** of the answer: it validates the values and renders them
    return DrivingFormOptionsSerializer(data).data  # type: ignore[arg-type]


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


def raise_flag(application: Any, flag: str, *, actor: Any = None, request: Any = None) -> None:
    """Keep a warning on the application (the age check raises ``Flag.AGE_CHECK``).

    The write is audited: the fact that the system flagged an applicant as under-age is exactly
    the kind of write that must be traceable (AGENTS.md §6). When the caller knows the actor
    (the form's save), the audit row is written here; otherwise ``save_form`` audits the flags
    it finds changed.
    """
    flags = list(application.flags or [])
    if flag in flags:
        return
    flags.append(flag)
    before = list(application.flags or [])
    application.flags = flags
    application.stamp(actor)
    application.save(update_fields=["flags", "updated_at", "updated_by"])
    if actor is None:
        return
    from apps.core import audit
    from apps.core.enums import AuditAction

    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=application.pk,
        before={"flags": before},
        after={"flags": flags},
        request=request,
    )


AGE_FLAG = Flag.AGE_CHECK


def open_driver_profile(app: Any, actor: Any) -> None:
    """A person gets a driver profile when they apply for a driving licence, and only then
    (ADR-X89)."""
    from apps.person import services as person_services

    if app.applicant_person is not None:
        person_services.ensure_driver_profile(actor=actor, person=app.applicant_person)
