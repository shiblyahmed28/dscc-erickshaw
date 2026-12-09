"""Filing a case from the officer app (M2.1). The web's own services decide everything: who pays,
how much, the repeat amount, the officer's area. One case per chosen offence, all or none.

The app names the profile it files from; the case subject follows from it: a vehicle, a driving
licence, or a person (as driver when they have a driver record, else as owner)."""

import hashlib
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.http import Http404

from apps.core import files
from apps.core.enums import FilePurpose
from apps.core.permissions import user_has_permission
from apps.enforcement import filing, idempotency, selectors, services
from apps.enforcement.enums import SubjectType
from apps.enforcement.models import EnfCase
from apps.person.models import DriverProfile, Person

PERMISSION = "violation.record"
MAX_PHOTOS = 3


def subject_of(kind: str, pk: Any) -> tuple[str, Any]:
    """(case subject type, id) for a profile of the app."""
    if kind == "vehicle":
        return SubjectType.VEHICLE, pk
    if kind == "licence":
        return SubjectType.DRIVING_LICENCE, pk
    driver = DriverProfile.objects.filter(person_id=pk).first()
    if driver is not None:
        return SubjectType.DRIVER, driver.pk
    if Person.objects.filter(pk=pk).exists():
        return SubjectType.OWNER, pk
    raise Http404


def options(user: Any) -> dict[str, Any]:
    """Offences with today's fine and the police divisions this officer may file for."""
    found = filing.options(user)
    return {"offences": found["offences"], "divisions": found["divisions"]}


def _preview(user: Any, kind: str, pk: Any, codes: list[str]) -> dict[str, Any]:
    subject_type, subject_id = subject_of(kind, pk)
    return filing.preview(
        user, subject_type=subject_type, subject_id=subject_id, offence_codes=codes
    )


def preview(user: Any, *, profile_type: str, profile_id: Any, offence_codes: list[str]) -> Any:
    found = _preview(user, profile_type, profile_id, offence_codes)
    return {
        "payer": found["payer"],
        "payer_role": found["payer_role"],
        "informed_owner": found["informed_owner"],
        "lines": found["fines"],
        "total": found["total"],
    }


class Filed:
    """The cases of one filing, remembered under one idempotency key."""

    def __init__(self, cases: list[EnfCase]) -> None:
        self.cases = cases
        self.pk = ",".join(str(c.pk) for c in cases)


def file(
    request: Any,
    *,
    profile_type: str,
    profile_id: Any,
    offence_codes: list[str],
    police_division_id: Any,
    place: str,
    note: str,
    photos: list[Any],
) -> tuple[Filed, bool]:
    user = request.user
    subject_type, subject_id = subject_of(profile_type, profile_id)
    digests = []
    for photo in photos:
        digests.append(hashlib.sha256(photo.read()).hexdigest())
        photo.seek(0)
    fingerprint = {
        "subject": [str(subject_type), str(subject_id)],
        "offences": offence_codes,
        "division": str(police_division_id),
        "place": place,
        "note": note,
        "photos": digests,
    }

    def create() -> Filed:
        # photos and cases together: a refused filing leaves no evidence rows behind
        with transaction.atomic():
            ids = [
                files.upload(
                    actor=user,
                    uploaded_file=photo,
                    purpose=FilePurpose.EVIDENCE,
                    app="enforcement",
                    request=request,
                ).pk
                for photo in photos
            ]
            return Filed(
                services.file_cases(
                    actor=user,
                    offence_codes=offence_codes,
                    subject_type=subject_type,
                    subject_id=subject_id,
                    police_division_id=police_division_id,
                    place=place,
                    notes=note,
                    evidence_file_ids=ids,
                    request=request,
                )
            )

    def load(joined: str) -> Filed | None:
        wanted = joined.split(",")
        scoped = selectors.scoped_cases(user, PERMISSION).filter(pk__in=wanted)
        found = {str(c.pk): c for c in scoped}
        return Filed([found[i] for i in wanted]) if len(found) == len(wanted) else None

    return idempotency.run_once(request, "mobile-cases", fingerprint, create, load)


def result(filed: Filed) -> dict[str, Any]:
    total = Decimal("0")
    rows = []
    for case in filed.cases:
        payable = case.fine_invoice.total if case.fine_invoice else case.fine_amount
        total += payable
        rows.append(
            {
                "case_id": str(case.pk),
                "case_number": case.case_no,
                "title_bn": case.offence_type.title_bn,
                "title_en": case.offence_type.title_en,
                "amount": f"{payable:.2f}",
            }
        )
    payer = filed.cases[0].owner_person
    return {
        "case_id": rows[0]["case_id"],
        "case_number": rows[0]["case_number"],
        "cases": rows,
        "total": f"{total:.2f}",
        "payer": {"name_bn": payer.name_bn, "name_en": payer.name_en} if payer else None,
    }


def may_attach(user: Any) -> bool:
    """The web's rule for evidence: an upload needs ``file.upload``."""
    return user_has_permission(user, "file.upload")
