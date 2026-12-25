"""Person write paths (AGENTS.md hard rules 2, 4, 5, 6).

The NID enters through ``create_person`` / ``update_person`` (validated, hashed, encrypted). Staff
see it in full (ADR-X01, ``pii.plain_nid``); it is never logged, put in an error message or stored
in plain text (audit rows keep it encrypted, ``audit.NID_SEALED_KEY``).
"""

from collections.abc import Mapping
from datetime import date
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, numbering, pdf, photos, pii, rules
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.models import File
from integrations.nid import (
    NidServiceUnavailable,
    check_provider,
    get_checker,
    get_verifier,
    verify_mode,
)

from . import addresses
from .enums import (
    CardStatus,
    DocumentStatus,
    DocumentType,
    NidCheckResult,
    NidVerifyStatus,
    TrainingStatus,
)
from .models import (
    DriverCard,
    DriverProfile,
    NidCheck,
    OwnerProfile,
    Person,
    PersonDocument,
    TrainingRecord,
)

# fields a caller may set on a person (the NID has its own path)
PERSON_FIELDS = (
    "name_bn",
    "name_en",
    "father_name",
    "mother_name",
    "spouse_name",
    "date_of_birth",
    "gender",
    "mobile",
    "email",
    "occupation",
    "education",
    "education_other",
    "marital_status",
    "dependants_count",
    "present_address",
    "permanent_address",
    "present_ward",
    "photo_file",
    # R1.3 structured addresses (resolved by ``addresses.expand``)
    "present_area",
    "present_area_other_text",
    "present_ward_overridden",
    "present_op_zone",
    "present_address_line",
    "permanent_area",
    "permanent_area_other_text",
    "permanent_ward",
    "permanent_ward_overridden",
    "permanent_op_zone",
    "permanent_address_line",
    "permanent_is_outside_dscc",
    "permanent_outside_text",
)
DRIVER_FIELDS = (
    "blood_group",
    "training_status",
)
_SNAPSHOT = (
    "nid_encrypted",  # sealed by ``audit.snapshot``: the audit viewer shows the full NID
    "nid_last4",
    *PERSON_FIELDS,
    "nid_verify_status",
    "nid_verified_by",
    "nid_verified_at",
)
_SNAPSHOT_FKS = {
    "present_ward": "present_ward_id",
    "photo_file": "photo_file_id",
    "present_area": "present_area_id",
    "present_op_zone": "present_op_zone_id",
    "permanent_area": "permanent_area_id",
    "permanent_ward": "permanent_ward_id",
    "permanent_op_zone": "permanent_op_zone_id",
}


def _snap(person: Person) -> dict[str, Any]:
    wanted = [_SNAPSHOT_FKS.get(f, f) for f in _SNAPSHOT]
    return audit.snapshot(person, wanted)


def _today() -> date:
    return timezone.localdate()


def _exists_error(person: Person) -> ConflictError:
    bn, en = message_pair("PERSON_EXISTS")
    return ConflictError(
        "PERSON_EXISTS",
        bn,
        en,
        data={
            "person_id": str(person.pk),
            "name_bn": person.name_bn,
        },
    )


def _clean(fields: Mapping[str, Any]) -> dict[str, Any]:
    unknown = set(fields) - set(PERSON_FIELDS)
    if unknown:
        raise TypeError(f"unknown person fields: {sorted(unknown)}")
    return dict(fields)


# ------------------------------------------------------------------ eligibility


def assert_owner_eligible(person: Person, on: date | None = None) -> None:
    """Rule ``MIN_AGE`` (Rule 4(1)): an owner must be old enough on ``on`` (default today)."""
    when = on or _today()
    minimum = rules.int_("MIN_AGE", when)
    if person.age_on(when) < minimum:
        raise BusinessRuleError.from_code("PERSON_TOO_YOUNG_OWNER", min_age=minimum)


def assert_driver_eligible(person: Person, on: date | None = None) -> None:
    """Rule ``MIN_DRIVER_AGE`` (DSCC policy): a driver must be old enough on ``on``."""
    when = on or _today()
    minimum = rules.int_("MIN_DRIVER_AGE", when)
    if person.age_on(when) < minimum:
        raise BusinessRuleError.from_code("PERSON_TOO_YOUNG_DRIVER", min_age=minimum)


# ------------------------------------------------------------------ persons


def create_person(
    *,
    actor: Any,
    nid: str | None = None,
    as_owner: bool = False,
    as_driver: bool = False,
    request: Any = None,
    **fields: Any,
) -> Person:
    """Register a person. 409 ``PERSON_EXISTS`` (with the existing id) when the NID is known."""
    clean = addresses.expand(_clean(fields))
    normalised = pii.validate_nid(nid) if nid and nid.strip() else None
    digest = pii.nid_hash(normalised) if normalised else None
    with transaction.atomic():
        if digest:
            existing = Person.objects.filter(nid_hash=digest).first()
            if existing is not None:
                raise _exists_error(existing)
        person = Person(
            nid_hash=digest,
            nid_encrypted=pii.encrypt(normalised) if normalised else None,
            nid_last4=normalised[-4:] if normalised else "",
            **clean,
        )
        person.stamp(actor)
        try:
            with transaction.atomic():  # a lost race becomes the same 409, not a 500
                person.save()
        except IntegrityError:
            winner = Person.objects.filter(nid_hash=digest).first()
            if winner is None:
                raise
            raise _exists_error(winner) from None
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="person.person",
            entity_id=person.pk,
            after=_snap(person),
            request=request,
        )
        _report_unlisted(actor, clean, person)
        if as_owner:
            ensure_owner_profile(actor=actor, person=person, request=request)
        if as_driver:
            ensure_driver_profile(actor=actor, person=person, request=request)
    return person


def _report_unlisted(actor: Any, resolved: dict[str, Any], person: Person) -> None:
    """An area typed under "Other" goes to the officers' unlisted-areas queue (R1.2/R1.3)."""
    from apps.geo import area_services

    for prefix in ("present", "permanent"):
        other = resolved.get(f"{prefix}_area_other_text")
        ward = resolved.get(f"{prefix}_ward")
        if other and ward is not None and not resolved.get(f"{prefix}_area"):
            area_services.report_unlisted(
                actor=actor, ward=ward, text=other, source_ref=f"person:{person.pk}"
            )


def update_person(
    *,
    actor: Any,
    person: Person,
    nid: str | None = None,
    reason: str = "",
    request: Any = None,
    **fields: Any,
) -> Person:
    """Change person details. A new NID needs a reason, re-hashes, and resets verification."""
    clean = _clean(fields)
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        before = _snap(locked)
        clean = addresses.expand(clean, locked)
        for name, value in clean.items():
            setattr(locked, name, value)
        extra: dict[str, Any] = {}
        if nid is not None:
            normalised = pii.validate_nid(nid)
            digest = pii.nid_hash(normalised)
            if digest != locked.nid_hash:
                # adding a NID to a person who has none needs no reason; changing one does
                if locked.nid_hash and not reason.strip():
                    raise BusinessRuleError.from_code("NID_CHANGE_REASON_REQUIRED")
                other = Person.objects.filter(nid_hash=digest).exclude(pk=locked.pk).first()
                if other is not None:
                    raise _exists_error(other)
                locked.nid_hash = digest
                locked.nid_encrypted = pii.encrypt(normalised)
                locked.nid_last4 = normalised[-4:]
                locked.nid_verify_status = NidVerifyStatus.UNVERIFIED
                locked.nid_verified_by = None
                locked.nid_verified_at = None
                extra = {"nid_changed": True, "reason": reason.strip()}
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="person.person",
            entity_id=locked.pk,
            before=before,
            after={**_snap(locked), **extra},
            request=request,
        )
        _report_unlisted(actor, clean, locked)
    return locked


# ------------------------------------------------------------------ profiles


def ensure_owner_profile(*, actor: Any, person: Person, request: Any = None) -> OwnerProfile:
    """The owner profile, created with its ``owner_no`` on first use (idempotent)."""
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        existing = OwnerProfile.objects.filter(person=locked).first()
        if existing is not None:
            return existing
        assert_owner_eligible(locked)
        profile = OwnerProfile(person=locked, owner_no=numbering.owner_no(_today().year))
        profile.stamp(actor)
        profile.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="person.owner_profile",
            entity_id=profile.pk,
            after={"person_id": str(locked.pk), "owner_no": profile.owner_no},
            request=request,
        )
        return profile


def ensure_driver_profile(*, actor: Any, person: Person, request: Any = None) -> DriverProfile:
    """The driver profile, created with its system ``driver_no`` at once (idempotent)."""
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        existing = DriverProfile.objects.filter(person=locked).first()
        if existing is not None:
            return existing
        assert_driver_eligible(locked)
        profile = DriverProfile(person=locked, driver_no=numbering.driver_no(_today().year))
        profile.stamp(actor)
        profile.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="person.driver_profile",
            entity_id=profile.pk,
            after={"person_id": str(locked.pk), "driver_no": profile.driver_no},
            request=request,
        )
        return profile


def update_driver_profile(
    *, actor: Any, person: Person, request: Any = None, **fields: Any
) -> DriverProfile:
    unknown = set(fields) - set(DRIVER_FIELDS)
    if unknown:
        raise TypeError(f"unknown driver fields: {sorted(unknown)}")
    with transaction.atomic():
        profile = DriverProfile.objects.select_for_update().filter(person=person).first()
        if profile is None:
            raise BusinessRuleError.from_code("DRIVER_PROFILE_REQUIRED")
        before = audit.snapshot(profile, DRIVER_FIELDS)
        for name, value in fields.items():
            setattr(profile, name, value)
        profile.stamp(actor)
        profile.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="person.driver_profile",
            entity_id=profile.pk,
            before=before,
            after=audit.snapshot(profile, DRIVER_FIELDS),
            request=request,
        )
    return profile


# ------------------------------------------------------------------ documents & training


def _person_file(file_id: Any) -> File:
    file = File.objects.filter(pk=file_id, purpose=FilePurpose.PERSON_DOC).first()
    if file is None:
        raise BusinessRuleError.from_code("DOCUMENT_NOT_FOUND")
    return file


def _link_document(
    *, actor: Any, person: Person, doc_type: str, file: File, request: Any = None
) -> PersonDocument:
    """The person's own document of ``doc_type``, pointing at ``file``.

    The file is **given**, not looked up: the caller has already established that the file is the
    one it should attach (it was uploaded for this person, or it is this application's own
    document). ``add_document`` is the public path, which looks the file up and checks the
    purpose; this one is for the paths that copy an **application** document onto the person
    (the licence PDFs print the person's photo — X9.1, ADR-X76).
    """
    doc = PersonDocument(person=person, doc_type=DocumentType(doc_type), file=file)
    doc.stamp(actor)
    with transaction.atomic():
        doc.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="person.document",
            entity_id=doc.pk,
            after={"person_id": str(person.pk), "doc_type": doc.doc_type, "file_id": str(file.pk)},
            request=request,
        )
    return doc


def add_document(
    *, actor: Any, person: Person, doc_type: str, file_id: Any, request: Any = None
) -> PersonDocument:
    file = _person_file(file_id)
    if PersonDocument.objects.filter(file=file).exclude(person=person).exists():
        raise BusinessRuleError.from_code("DOCUMENT_NOT_FOUND")  # another person's paper
    if doc_type == DocumentType.PHOTO:
        photos.prepare(actor=actor, file=file, request=request)  # X17
    return _link_document(actor=actor, person=person, doc_type=doc_type, file=file, request=request)


def copy_photo_from_application(
    *, actor: Any, person: Person, application: Any, request: Any = None
) -> PersonDocument | None:
    """Copy the photo of an application onto the person, so the person's own photo document
    exists (the licence and the card PDFs print it).

    A licence application carries the photo as an **application** document; the person has no
    photo document of their own until one is created here. The newest photo wins: a renewal's
    fresh photo is copied over an older one, a photo given after the application is kept (X17
    review).

    The file is the **application's own** photo file, whose purpose is ``APPLICATION_DOC`` — the
    public ``add_document`` path only accepts a ``PERSON_DOC`` file, so the copy is made through
    ``_link_document`` (which takes the file it is given). It did not go through the public path
    before: the copy raised ``DOCUMENT_NOT_FOUND`` for every photo uploaded the normal way, so
    the learner permit could never be issued (X9.1, ADR-X76).
    """
    doc_type = DocumentType.PHOTO
    from apps.workflow.models import ApplicationDocument

    app_doc = (
        ApplicationDocument.objects.filter(
            application=application, doc_type="PHOTO", file__isnull=False
        )
        .exclude(status=DocumentStatus.REJECTED)
        .select_related("file")
        .order_by("-created_at")
        .first()
    )
    if app_doc is None or app_doc.file is None:  # the query excludes a missing file (mypy)
        return None
    own = PersonDocument.objects.filter(person=person, doc_type=doc_type)
    if (
        own.filter(file=app_doc.file).exists()
        or own.exclude(status=DocumentStatus.REJECTED)
        .filter(created_at__gte=app_doc.created_at)
        .exists()
    ):
        return None
    return _link_document(
        actor=actor,
        person=person,
        doc_type=doc_type,
        file=app_doc.file,
        request=request,
    )


def verify_document(
    *, actor: Any, document: PersonDocument, status: str, remarks: str = "", request: Any = None
) -> PersonDocument:
    if status not in (DocumentStatus.VERIFIED, DocumentStatus.REJECTED):
        raise ValueError("status must be VERIFIED or REJECTED")
    with transaction.atomic():
        before = {"status": document.status}
        document.status = DocumentStatus(status)
        document.remarks = remarks
        document.verified_by = actor
        document.verified_at = timezone.now()
        document.stamp(actor)
        document.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="person.document",
            entity_id=document.pk,
            before=before,
            after={"status": document.status, "remarks": remarks},
            request=request,
        )
    return document


def add_training_record(
    *,
    actor: Any,
    person: Person,
    provider: str,
    course: str,
    completed_on: date,
    certificate_no: str = "",
    file_id: Any = None,
    request: Any = None,
) -> TrainingRecord:
    file = _person_file(file_id) if file_id else None
    with transaction.atomic():
        record = TrainingRecord(
            person=person,
            provider=provider,
            course=course,
            completed_on=completed_on,
            certificate_no=certificate_no,
            file=file,
        )
        record.stamp(actor)
        record.save()
        profile = DriverProfile.objects.filter(person=person).first()
        if profile is not None and profile.training_status != TrainingStatus.COMPLETED:
            profile.training_status = TrainingStatus.COMPLETED
            profile.stamp(actor)
            profile.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="person.training_record",
            entity_id=record.pk,
            after={"person_id": str(person.pk), "course": course, "completed_on": completed_on},
            request=request,
        )
    return record


# ------------------------------------------------------------------ NID verification


_NID_VERIFIED_HOOKS: list[Any] = []


def register_nid_verified_hook(fn: Any) -> None:
    """``fn(person)`` runs inside the transaction that marks a person's NID as verified."""
    if fn not in _NID_VERIFIED_HOOKS:
        _NID_VERIFIED_HOOKS.append(fn)


def _nid_verified(person: Person) -> None:
    for hook in _NID_VERIFIED_HOOKS:
        hook(person)


def verify_nid(*, actor: Any, person: Person, request: Any = None) -> Person:
    """Check the NID according to ``NID_VERIFY_MODE`` and record who/when."""
    mode = verify_mode()
    if mode == "off":
        raise BusinessRuleError.from_code("NID_VERIFY_DISABLED")
    if not person.has_nid:
        raise BusinessRuleError.from_code("NID_NOT_SET")
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        before = {"nid_verify_status": locked.nid_verify_status}
        if mode == "manual":
            has_copy = PersonDocument.objects.filter(
                person=locked, doc_type=DocumentType.NID_COPY, status=DocumentStatus.VERIFIED
            ).exists()
            if not has_copy:
                raise BusinessRuleError.from_code("NID_COPY_REQUIRED")
            status = NidVerifyStatus.MANUAL_VERIFIED
        else:
            result = get_verifier().verify(
                pii.decrypt(bytes(locked.nid_encrypted or b"")),
                locked.date_of_birth.isoformat(),
                locked.name_en or locked.name_bn,
            )
            status = NidVerifyStatus.API_VERIFIED if result.ok else NidVerifyStatus.FAILED
        locked.nid_verify_status = status
        locked.nid_verified_by = actor
        locked.nid_verified_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        if status != NidVerifyStatus.FAILED:
            _nid_verified(locked)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="person.person",
            entity_id=locked.pk,
            before=before,
            after={"nid_verify_status": status, "mode": mode},
            request=request,
        )
    return locked


def _run_check(nid: str, fields: dict[str, str]) -> Any:
    """Ask the NID service; a service that is off or does not answer is a clear refusal."""
    if check_provider() == "off":
        raise BusinessRuleError.from_code("NID_CHECK_DISABLED")
    try:
        return get_checker().check(nid, fields)
    except NidServiceUnavailable:  # the reason stays out of the message (it could carry details)
        raise BusinessRuleError.from_code("NID_SERVICE_UNAVAILABLE") from None


def check_values(*, nid: str, fields: dict[str, str]) -> dict[str, Any]:
    """The counter wizard checks what was typed before anyone exists: nothing is stored."""
    if not str(nid or "").strip():
        raise BusinessRuleError.from_code("NID_CHECK_NEEDS_NID")
    clean = pii.validate_nid(nid)
    return _check_payload(_run_check(clean, fields))


def _check_payload(result: Any) -> dict[str, Any]:
    return {
        "result": result.result,
        "matched": list(result.matched),
        "mismatched": list(result.mismatched),
        "checked_at": result.checked_at,
        "provider": result.provider,
    }


def check_nid(
    *,
    actor: Any,
    person: Person,
    application_id: Any = None,
    request: Any = None,
    mark_verified: bool = True,
) -> dict[str, Any]:
    """ "Verify NID" (R3.3): compare the person's NID, names and date of birth with the NID service.
    Advisory: the check is recorded with the field names that differ (never their values), and a
    VERIFIED result fills the "NID checked" mark (``API_VERIFIED``) unless a person already holds a
    manual one. The values of a mismatch are returned once, for the officer's table."""
    if not person.has_nid:
        raise BusinessRuleError.from_code("NID_NOT_SET")
    nid = pii.decrypt(bytes(person.nid_encrypted or b""))
    fields = {
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "father_name": person.father_name,
        "mother_name": person.mother_name,
        "date_of_birth": person.date_of_birth.isoformat(),
    }
    result = _run_check(nid, fields)  # outside the transaction: a slow call holds no lock
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        row = NidCheck(
            person=locked,
            application_id=application_id,
            result=NidCheckResult(result.result),
            matched=list(result.matched),
            mismatched=[{"field": m.get("field", "")} for m in result.mismatched],
            provider=result.provider,
            checked_by=actor if getattr(actor, "pk", None) else None,
            checked_at=timezone.now(),
        )
        row.stamp(actor)
        row.save()
        if (
            mark_verified  # the automatic check at submit shows the result but marks nothing
            and result.result == NidCheckResult.VERIFIED
            and locked.nid_verify_status == NidVerifyStatus.UNVERIFIED
        ):
            locked.nid_verify_status = NidVerifyStatus.API_VERIFIED
            locked.nid_verified_by = actor
            locked.nid_verified_at = timezone.now()
            locked.stamp(actor)
            locked.save()
            _nid_verified(locked)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="person.nid_check",
            entity_id=row.pk,
            after={
                "person_id": str(locked.pk),
                "application_id": str(application_id) if application_id else None,
                "result": row.result,
                "mismatched_fields": [m["field"] for m in row.mismatched],
            },
            request=request,
        )
    return {**_check_payload(result), "id": str(row.pk), "person_id": str(person.pk)}


# ------------------------------------------------------------------ driver ID card

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS_BN = [
    "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
]  # fmt: skip


def card_number(profile: DriverProfile) -> str:
    """The number printed on the card: the driver number for now (a separate card numbering would
    change only this function)."""
    return profile.driver_no


def photo_data_uri(person: Person, *, box: tuple[float, float] = (20, 25)) -> str:
    """The person's newest photo as a data URI ('' when none): printed on cards and licences.
    ``box`` is the width and height in mm it is printed in (the picture is cropped to it)."""
    return _photo_data_uri(person, box)


def _photo_data_uri(person: Person, box: tuple[float, float] = (20, 25)) -> str:
    """The person's newest PHOTO document, read safely and cropped to ``box`` (X17), or '' when
    there is none. One that cannot be read never hides an older good one; when none can be read,
    ``CARD_PHOTO_UNREADABLE``, and when the file store does not answer ``PHOTO_STORE_UNAVAILABLE``:
    a card with an empty box is no card, and the licence task tries again."""
    docs = (
        PersonDocument.objects.filter(person=person, doc_type=DocumentType.PHOTO)
        .exclude(status=DocumentStatus.REJECTED)
        .select_related("file")
        .order_by("-created_at")
    )
    failure: BusinessRuleError | None = None
    for doc in docs:
        if not doc.file.mime_type.startswith("image/"):
            continue
        try:
            return photos.embed_jpeg_uri(doc.file, box_w=box[0], box_h=box[1])
        except BusinessRuleError as exc:
            if exc.code == photos.STORE_DOWN:  # not an older photo because the store blinked
                raise
            failure = failure or exc
    if failure is not None:
        raise failure
    return ""


def issue_driver_card(
    *,
    actor: Any,
    person: Person,
    reason: str = "",
    previous_status: str = CardStatus.LOST,
    request: Any = None,
) -> DriverCard:
    """Issue (or re-issue) the driver ID card and its bilingual PDF.

    A re-issue marks the old ACTIVE card LOST or REVOKED and needs a reason; every card stays as
    history. Needs a driver profile and a driver who is old enough."""
    if previous_status not in (CardStatus.LOST, CardStatus.REVOKED):
        raise BusinessRuleError.from_code("CARD_STATUS_INVALID")
    with transaction.atomic():
        locked = Person.objects.select_for_update().get(pk=person.pk)
        profile = DriverProfile.objects.select_for_update().filter(person=locked).first()
        if profile is None:
            raise BusinessRuleError.from_code("DRIVER_PROFILE_REQUIRED")
        assert_driver_eligible(locked)
        today = _today()
        active = DriverCard.objects.filter(driver_profile=profile, status=CardStatus.ACTIVE).first()
        if active is not None:
            if not reason.strip():
                raise BusinessRuleError.from_code("REASON_REQUIRED")
            active.status = CardStatus(previous_status)
            active.status_reason = reason.strip()[:300]
            active.stamp(actor)
            active.save()
        last = DriverCard.objects.filter(driver_profile=profile).order_by("-version").first()
        version = (last.version if last else 0) + 1
        number = card_number(profile)
        file = pdf.render(
            "pdf/driver_card.html",
            {
                "name_bn": locked.name_bn,
                "name_en": locked.name_en,
                "card_no": number,
                "blood_group": profile.blood_group,
                "issued_on_en": f"{today.day} {today:%B %Y}",
                "issued_on_bn": (
                    f"{today.day} {MONTHS_BN[today.month - 1]} {today.year}".translate(BN_DIGITS)
                ),
                "photo_data_uri": _photo_data_uri(locked),
                "version": version,
            },
            actor=actor,
            name=f"driver-card-{number}-{version}.pdf",
            app="person",
            request=request,
        )
        card = DriverCard(
            driver_profile=profile,
            card_no=number,
            version=version,
            issued_on=today,
            status=CardStatus.ACTIVE,
            file=file,
        )
        card.stamp(actor)
        card.save()
        profile.card_no = number
        profile.card_issued_on = today
        profile.card_status = CardStatus.ACTIVE
        profile.stamp(actor)
        profile.save()
        audit.record(
            actor=actor,
            action=AuditAction.ISSUE,
            entity="person.driver_card",
            entity_id=card.pk,
            before=(
                {"card_id": str(active.pk), "status": "ACTIVE", "version": active.version}
                if active
                else None
            ),
            after={
                "driver_profile_id": str(profile.pk),
                "card_no": number,
                "version": version,
                "replaced": {"status": previous_status, "reason": reason.strip()}
                if active
                else None,
                "file_id": str(file.pk),
            },
            request=request,
        )
    return card
