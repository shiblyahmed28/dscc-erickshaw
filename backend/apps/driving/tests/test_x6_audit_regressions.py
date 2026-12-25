"""The Phase X6 audit regressions (2026-12-04).

Every test here is a **bug the audit found**: it would pass before the fix and fail after it, so
the rule it protects is proved (AGENTS.md §4: "every business rule has a test that fails if the
rule is removed").

The bugs, in the order the audit found them:

1. The learner permit and the driving licence carried **no photo**: the photo arrives as an
   *application* document and the licence PDF prints the *person's* photo document.
2. The mock NID check **never ran** for a driving application, so the verification officer's
   screen always said "not checked yet".
3. ``raise_flag`` wrote the application with **no audit record**.
4. A **passed** applicant could sit the exam again, and a later failure un-passed them.
5. ``record_absence`` **bypassed every retake rule** (the wait, the cap, the permit's validity).
6. ``next_attempt_no`` could **collide** with an existing attempt (a 500, not a clean refusal).
7. The **assignment refusal** was not audited, though the docs say it is.
8. The old ``DriverLicence`` rows were **never mapped** to DRIVING licences.
"""

# ruff: noqa: F811 (the fixtures are imported from the learner permit's and the exam's tests)
from datetime import UTC, date, datetime

import pytest
import time_machine

from apps.core import settings_services as setting
from apps.core import storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File
from apps.licensing.models import Licence
from apps.person.enums import DocumentType
from apps.person.models import PersonDocument
from apps.workflow import licence_apps
from apps.workflow.enums import ApplicationType
from apps.workflow.models import ApplicationDocument

from .test_x61_driving_licence import (  # noqa: F401 (the fixtures of the learner permit)
    applicant,
    officer,
    open_task,
    pay_learner_fee,
    start,
    submitted,
)
from .test_x62_exam import (  # noqa: F401 (the fixtures and helpers of the exam)
    centre,
    examiner,
    passing_run,
    slot_of,
    tomorrow,
    with_permit,
)
from .test_x63_driving_licence import (
    approve_exam,
    licensed,
    pass_the_exam,
    pay_licence_fee,
)
from .test_x63_driving_licence import (
    open_task as open_task_x63,
)

pytestmark = pytest.mark.django_db
T = ApplicationType


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    """An in-memory object store (no MinIO needed)."""
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(storage, "delete_object", lambda key: objects.pop(key, None))
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (f"https://files.test/{key}", datetime(2030, 1, 1, tzinfo=UTC)),
    )
    return objects


def _sections() -> dict:
    """A whole form (the sections of the driving application)."""
    from .test_x61_driving_licence import sections

    return sections()


def photo_file(actor, *, purpose: str = "APPLICATION_DOC") -> File:
    """A small PNG file row (the object itself is written by the store fixture).

    The purpose is ``APPLICATION_DOC`` — the purpose the **upload** gives it. The file used to
    be made as a ``PERSON_DOC``, which is why the copy onto the person worked in the test and
    failed in production: every photo a citizen or a counter sends is an application document
    (X9.1, ADR-X76). A photo the person already holds in the register is a ``PERSON_DOC``
    (``purpose="PERSON_DOC"``): that is the purpose ``person.services.add_document`` accepts."""
    n = File.objects.count() + 1
    return File.objects.create(
        bucket="b",
        object_key=f"person/photo{n}.png",
        original_name="photo.png",
        mime_type="image/png",
        size_bytes=8,
        sha256="0" * 64,
        purpose=purpose,
        uploaded_by=actor,
    )


def attach_photo(actor, app, file_row: File, *, verify: bool = True):
    """The applicant sends their photo with the application (the online flow)."""
    row = ApplicationDocument.objects.create(
        application=app,
        doc_type="PHOTO",
        file=file_row,
    )
    if verify:
        # the verification officer verifies the document (the DOCS_VERIFIED gate)
        row.status = "VERIFIED"
        row.verified_by = actor
        row.save(update_fields=["status", "verified_by"])
    return row


def _real_png() -> bytes:
    """A small, valid picture: X17 (ADR-X117) refuses to attach or print bytes that do not decode
    (the earlier fixture was only the 8-byte PNG signature)."""
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (200, 250), (90, 120, 150)).save(out, "PNG")
    return out.getvalue()


REAL_PNG = _real_png()

# ------------------------------------------------------------------ 1. the photo


def test_the_permit_carries_the_photo_the_applicant_sent(officer, applicant, object_store):
    """X6.1 audit bug 1: the permit PDF printed no photo at all.

    The photo arrives as an *application* document; the licence PDF prints the **person's** photo
    document. Nothing copied one to the other, so the permit was a blank-faced paper.
    """
    from apps.licensing import documents as licensing_documents

    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    file_row = photo_file(officer)
    object_store[file_row.object_key] = REAL_PNG
    attach_photo(officer, app, file_row)
    app = start(app, officer)
    app = pay_learner_fee(app, officer)
    from apps.workflow import approvals

    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()

    # the photo is now the person's own photo document
    assert PersonDocument.objects.filter(person=applicant, doc_type=DocumentType.PHOTO).exists(), (
        "the applicant's photo was never copied onto the person"
    )

    licence = Licence.objects.get(source_application=app)
    context = licensing_documents.context(licence)
    assert context["photo"].startswith("data:image/jpeg;base64,"), context["photo"][:40]


def test_the_driving_licence_carries_the_photo_the_applicant_sent(
    examiner, applicant, object_store
):
    """X6.3 inherits the same defect: the DRIVING licence carried no photo either."""
    from apps.licensing import documents as licensing_documents

    app = licence_apps.create(actor=examiner, type=T.DRIVING_LICENCE, applicant=applicant)
    file_row = photo_file(examiner)
    object_store[file_row.object_key] = REAL_PNG
    attach_photo(examiner, app, file_row)
    app = start(app, examiner)
    app = pay_learner_fee(app, examiner)
    from apps.workflow import approvals

    approvals.approve(actor=examiner, task=open_task(app), comment="ok")
    app.refresh_from_db()
    app = pass_the_exam(examiner, app)
    app = approve_exam(examiner, app)
    app = pay_licence_fee(examiner, app)
    task = open_task_x63(app, "DECISION")
    approvals.approve(actor=examiner, task=task, comment="ok")
    app.refresh_from_db()

    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    context = licensing_documents.context(licence)
    assert context["photo"].startswith("data:image/jpeg;base64,"), context["photo"][:40]


def test_a_photo_given_after_the_application_is_kept(officer, applicant, object_store):
    """The newest photo counts: the application's is not copied over a later one. (An older one no
    longer wins over a renewal's fresh photo, ADR-X122.)"""
    from apps.person import services as person_services

    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    other = photo_file(officer)
    object_store[other.object_key] = REAL_PNG
    attach_photo(officer, app, other)
    own = photo_file(officer, purpose="PERSON_DOC")
    object_store[own.object_key] = REAL_PNG
    person_services.add_document(
        actor=officer, person=applicant, doc_type=DocumentType.PHOTO, file_id=own.pk
    )
    app = start(app, officer)
    app = pay_learner_fee(app, officer)
    from apps.workflow import approvals

    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()

    docs = PersonDocument.objects.filter(person=applicant, doc_type=DocumentType.PHOTO)
    assert docs.count() == 1
    assert docs.first().file_id == own.pk


def test_the_photo_copy_is_audited(officer, applicant, object_store):
    """Every write is audited (AGENTS.md §6) — the copy included."""
    file_row = photo_file(officer)
    object_store[file_row.object_key] = REAL_PNG
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    attach_photo(officer, app, file_row)
    app = start(app, officer)
    app = pay_learner_fee(app, officer)
    from apps.workflow import approvals

    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()

    assert AuditLog.objects.filter(entity="person.document", action=AuditAction.CREATE).exists()


# ------------------------------------------------------------------ 2. the NID check


def _nid_answer():
    """The mock NID service's answer (the NID service is off in the tests)."""

    class _Answer:
        result = "VERIFIED"
        matched = ("name_bn", "name_en", "date_of_birth")
        mismatched = ()
        checked_at = ""
        provider = "mock"

    return _Answer()


def test_the_nid_check_runs_when_the_application_is_submitted(
    officer, applicant, django_capture_on_commit_callbacks, monkeypatch
):
    """X6.1 audit bug 2: the mock NID check never ran for a driving application.

    The registration workflow runs it on the submit; the licence workflow did not, so the
    verification officer's screen always said "not checked yet".
    """
    from apps.person import services as person_services
    from apps.person.models import NidCheck

    monkeypatch.setattr(person_services, "_run_check", lambda nid, fields: _nid_answer())
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    with django_capture_on_commit_callbacks(execute=True):
        start(app, officer)
    assert NidCheck.objects.filter(application_id=app.pk).exists(), "no NID check was run"


def test_the_verification_summary_shows_the_nid_check(
    officer, applicant, django_capture_on_commit_callbacks, monkeypatch
):
    """The officer's panel reads the check's result (it was always empty)."""
    from apps.driving import services as driving_services
    from apps.person import services as person_services

    monkeypatch.setattr(person_services, "_run_check", lambda nid, fields: _nid_answer())
    app = licence_apps.create(actor=officer, type=T.DRIVING_LICENCE, applicant=applicant)
    with django_capture_on_commit_callbacks(execute=True):
        app = start(app, officer)
    summary = driving_services.verification_summary(app)
    assert summary["nid_check"]["result"], summary["nid_check"]


def test_the_verification_officer_may_run_the_nid_check(officer, applicant):
    """The officer holds the permission that runs the check (there was no button at all)."""
    from apps.iam.registry import DEFAULT_ROLES

    role = next(r for r in DEFAULT_ROLES if r.code == "licence_verification_officer")
    assert "person.nid_verify" in role.permissions, sorted(role.permissions)


# ------------------------------------------------------------------ 3. the flag write


def test_the_age_flag_is_audited(officer, applicant):
    """X6.1 audit bug 3: ``raise_flag`` wrote the application with no audit record.

    The flag is raised when the form is saved (the submit refuses the applicant afterwards), so
    the save is where the audit row is written.
    """
    from apps.person.models import Person
    from apps.person.tests.factories import make_person
    from apps.workflow import licence_apps as la

    young = make_person(
        officer, name_bn="ছোট্ট রাফি", name_en="SHAPTO RAFI", date_of_birth=date(1990, 5, 1)
    )
    app = la.create(actor=officer, type=T.DRIVING_LICENCE, applicant=young)
    # the register's date of birth is corrected after the creation (XR-2 refuses it there)
    Person.objects.filter(pk=young.pk).update(date_of_birth=date(2015, 5, 1))
    la.save_form(actor=officer, application=app, sections=_sections(), request=None)
    app.refresh_from_db()
    assert "AGE_CHECK" in (app.flags or []), app.flags
    assert AuditLog.objects.filter(
        entity="workflow.application", action=AuditAction.UPDATE
    ).exists(), "the flag was written with no audit record"


# ------------------------------------------------------------------ 4-6. the exam rules


def test_a_passed_applicant_cannot_sit_the_exam_again(examiner, applicant):
    """X6.2 audit bug 4: a passed applicant could sit the exam again.

    ``retake_available_on`` is ``None`` once the exam is passed and the attempt count is below
    the cap, so the retake gate let a second attempt through — and a later failure flipped the
    state back from EXAM_PASSED to EXAM_FAILED.
    """
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()
    assert app.state == "EXAM_PASSED"

    with pytest.raises(BusinessRuleError) as caught:
        exam.assert_can_attempt(app)
    assert caught.value.code == "DL_EXAM_ALREADY_PASSED", caught.value.code


def test_a_passed_applicant_cannot_record_a_second_attempt(examiner, applicant):
    """The gate is enforced at the door, not only in the summary."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()

    second = passing_run(examiner, app)
    with pytest.raises(BusinessRuleError) as caught:
        exam.record_attempt(actor=examiner, app=app, run=second)
    assert caught.value.code == "DL_EXAM_ALREADY_PASSED", caught.value.code
    app.refresh_from_db()
    assert app.state == "EXAM_PASSED"


def test_an_absence_cannot_bypass_the_retake_rules(examiner, applicant, centre):
    """X6.2 audit bug 5: ``record_absence`` never called the retake gate.

    An examiner could record an absence when the attempts were exhausted, before the wait was
    over, or after the permit had expired — and because the attempt number was
    ``attempts_made + 1``, an absence past the cap wrote an attempt beyond the cap.
    """
    from apps.driving import exam
    from apps.licensing import appointments
    from apps.licensing.enums import AppointmentPurpose

    setting.change_setting(actor=examiner, key="DL_MAX_ATTEMPTS", value=1)
    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    appointment = appointments.schedule(
        actor=examiner, application=app, purpose=AppointmentPurpose.DL_EXAM, slot_id=slot.pk
    )
    # one attempt, so the cap is reached
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()

    with pytest.raises(BusinessRuleError) as caught:
        exam.record_absence(actor=examiner, app=app, appointment=appointment)
    assert caught.value.code in (
        "DL_EXAM_ATTEMPTS_EXHAUSTED",
        "DL_EXAM_ALREADY_PASSED",
    ), caught.value.code


def test_an_absence_respects_the_retake_wait(examiner, applicant, centre):
    """The wait applies to the absence too (it counts as an attempt).

    The applicant failed the exam, so the wait before the next attempt runs. An absence during
    the wait was recorded as though the wait did not apply — the applicant then sat the exam
    early.
    """
    from apps.driving import exam
    from apps.licensing import appointments
    from apps.licensing.enums import AppointmentPurpose

    from .test_x62_exam import failing_run

    setting.change_setting(actor=examiner, key="DL_RETAKE_WAIT_DAYS", value=7)
    app = with_permit(examiner, applicant)
    # a failed attempt: the wait runs from its day
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()

    slot = slot_of(examiner, centre)
    appointment = appointments.schedule(
        actor=examiner, application=app, purpose=AppointmentPurpose.DL_EXAM, slot_id=slot.pk
    )
    # the examiner writes it down on the day of the exam — inside the wait
    with (
        time_machine.travel(tomorrow(), tick=False),
        pytest.raises(BusinessRuleError) as caught,
    ):
        exam.record_absence(actor=examiner, app=app, appointment=appointment)
    assert caught.value.code == "DL_EXAM_WAIT_NOT_OVER", caught.value.code


def test_the_attempt_number_never_collides_with_an_existing_one(examiner, applicant, centre):
    """X6.2 audit bug 6: ``next_attempt_no`` could return a number that was already taken.

    ``attempts_made`` leaves the ABSENT rows out when ``DL_MISSED_COUNTS_AS_ATTEMPT`` is off, so
    the next number was one that already existed and the unique constraint raised an
    ``IntegrityError`` (a 500) instead of a clean refusal.
    """
    from apps.driving import exam
    from apps.driving.models import DrivingExamAttempt
    from apps.licensing import appointments
    from apps.licensing.enums import AppointmentPurpose

    setting.change_setting(actor=examiner, key="DL_MISSED_COUNTS_AS_ATTEMPT", value=False)
    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    appointment = appointments.schedule(
        actor=examiner, application=app, purpose=AppointmentPurpose.DL_EXAM, slot_id=slot.pk
    )
    # the examiner writes it down on the day of the exam
    with time_machine.travel(tomorrow(), tick=False):
        exam.record_absence(actor=examiner, app=app, appointment=appointment)
    app.refresh_from_db()

    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()
    assert app.state == "EXAM_PASSED"

    numbers = list(
        DrivingExamAttempt.objects.filter(application=app).values_list("attempt_no", flat=True)
    )
    assert len(numbers) == len(set(numbers)), numbers


# ------------------------------------------------------------------ 7. the assignment refusal


def test_the_assignment_refusal_is_audited(officer, applicant):
    """X6.3 audit bug 7: the refusal raised an error but wrote no audit record.

    ``docs/BUSINESS_RULES.md`` says the refusal "is neutral and audited".
    """
    from apps.fleet import services as fleet_services

    setting.change_setting(actor=officer, key="DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT", value=True)
    before = AuditLog.objects.count()
    with pytest.raises(BusinessRuleError) as caught:
        fleet_services.assert_driver_licence_valid(applicant, date(2026, 12, 4), actor=officer)
    assert caught.value.code == "DRIVER_LICENCE_REQUIRED", caught.value.code
    assert AuditLog.objects.count() > before, "the refusal wrote no audit record"


# ------------------------------------------------------------------ 8. the old rows


def test_the_old_driver_cards_are_mapped_to_driving_licences(officer, applicant):
    """X6.3: the old ``DriverLicence`` rows are mapped to DRIVING licences (demo data).

    The old driver card is retired for new work, but the cards that are already there stay
    readable — and a DRIVING licence exists for each of them. The mapping is a **data migration**
    (``licensing/0008``), so it is run here the way the migration runs it.
    """
    from apps.person.models import DriverLicence, DriverProfile
    from apps.person.tests.factories import make_person

    owner = make_person(officer, name_bn="পুরোনো চালক", name_en="OLD DRIVER")
    profile = DriverProfile.objects.create(person=owner, driver_no="OLD-DRV-0001")
    old = DriverLicence.objects.create(
        driver_profile=profile,
        licence_no="OLD-DL-0001",
        issue_date=date(2024, 3, 1),
        expiry_date=date(2029, 3, 1),
        status="ACTIVE",
    )

    _run_the_legacy_mapping()

    licence = Licence.objects.filter(legacy_reference=f"DRIVER_CARD:{old.pk}").first()
    assert licence is not None, "the old card was not mapped to a DRIVING licence"
    assert licence.kind == "DRIVING", licence.kind
    assert licence.holder_person_id == owner.pk
    assert licence.legacy_reference == f"DRIVER_CARD:{old.pk}"
    assert licence.valid_from == old.issue_date
    assert licence.valid_until is not None and licence.valid_until > old.issue_date


def test_the_legacy_mapping_is_reversible(officer):
    """The mapping runs backwards: the mapped licences go, the old cards stay (nothing is lost).

    AGENTS.md §4: a migration must run backwards as well as forwards.
    """
    from apps.person.models import DriverLicence, DriverProfile
    from apps.person.tests.factories import make_person

    owner = make_person(officer, name_bn="পুরোনো চালক দ্বিতীয়", name_en="OLD DRIVER TWO")
    profile = DriverProfile.objects.create(person=owner, driver_no="OLD-DRV-0002")
    old = DriverLicence.objects.create(
        driver_profile=profile,
        licence_no="OLD-DL-0002",
        issue_date=date(2023, 6, 15),
        expiry_date=date(2028, 6, 15),
        status="ACTIVE",
    )

    _run_the_legacy_mapping()
    assert Licence.objects.filter(legacy_reference=f"DRIVER_CARD:{old.pk}").exists()

    _run_the_legacy_mapping(backwards=True)
    assert not Licence.objects.filter(legacy_reference=f"DRIVER_CARD:{old.pk}").exists()
    assert DriverLicence.objects.filter(pk=old.pk).exists(), "the old card was deleted"


def _run_the_legacy_mapping(*, backwards: bool = False) -> None:
    """Run the ``licensing/0008`` data migration the way Django runs it.

    The module's name starts with a digit, so it is loaded by path (``importlib``) rather than by
    an ``import`` statement. The real migration runner passes the *historical* models registry;
    the test passes the live one, which is the same shape for these models.
    """
    import importlib

    from django.apps import apps as django_apps

    module = importlib.import_module(
        "apps.licensing.migrations.0008_x63_map_legacy_driver_licences"
    )
    if backwards:
        module.backward(django_apps, None)
    else:
        module.forward(django_apps, None)


# ------------------------------------------------------------------ 9. the closed permit


def test_the_driving_licence_shows_the_closed_learner_permit(examiner, applicant):
    """ADR-X54: the permit stays readable **on the driving licence's page**.

    The permit is the record of what the holder did between the learner stage and the licence, so
    an officer reading the driving licence must see it there. The API did not carry it: the
    permit was only in the citizen's list and in its own PDF.
    """
    from apps.licensing.serializers import LicenceDetailSerializer

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    permit = Licence.objects.get(source_application=app, kind="LEARNER")
    assert permit.status == "CLOSED", permit.status

    data = LicenceDetailSerializer(licence).data
    assert data["learner_permit"] is not None, "the driving licence does not carry its permit"
    assert data["learner_permit"]["licence_no"] == permit.licence_no
    assert data["learner_permit"]["status"] == "CLOSED"
    assert data["learner_permit"]["status_reason"] == "DL_SUPERSEDED_BY_DRIVING_LICENCE"


def test_a_licence_without_a_permit_carries_none(examiner, applicant):
    """A licence that did not come from a driving application carries no permit."""
    from apps.licensing.serializers import LicenceDetailSerializer

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    licence.source_application = None
    licence.save(update_fields=["source_application"])
    assert LicenceDetailSerializer(licence).data["learner_permit"] is None


def test_the_permit_stays_a_licence_of_its_own(examiner, applicant):
    """The permit is **closed**, not deleted: it is still in the citizen's list (ADR-X54)."""
    from apps.iam.models import User
    from apps.licensing import selectors as licensing_selectors

    app = licensed(examiner, applicant)
    permit = Licence.objects.get(source_application=app, kind="LEARNER")
    assert permit.pk is not None, "the permit was deleted instead of closed"
    assert permit.status == "CLOSED"

    citizen = User.objects.filter(person=applicant).first()
    if citizen is not None:
        listed = licensing_selectors.citizen_licences(citizen)
        assert listed.filter(pk=permit.pk).exists(), "the closed permit left the citizen's list"


def test_a_failed_permit_close_leaves_no_driving_licence(examiner, applicant, monkeypatch):
    """The issue and the close of the permit are **one** transaction.

    If the permit cannot be closed, the driving licence must not stay behind: the applicant would
    hold two live driving documents and the city would not know which one is the real one.
    """
    from apps.driving import issue as driving_issue

    app = with_permit(examiner, applicant)

    def _boom(**_: object) -> None:
        raise RuntimeError("the permit could not be closed")

    monkeypatch.setattr(driving_issue, "close_permit", _boom)
    with pytest.raises(RuntimeError):
        driving_issue._issue_driving_licence(app, examiner)

    assert not Licence.objects.filter(source_application=app, kind="DRIVING").exists(), (
        "the driving licence stayed behind after the permit failed to close"
    )
