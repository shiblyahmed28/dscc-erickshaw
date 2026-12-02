# ruff: noqa: F811
"""P3.4: atomic registration issuance, dates, serials, QR, cycle 1, documents."""

import io
import threading
from datetime import date

import pytest
import time_machine
from django.db import connection
from pypdf import PdfReader

from apps.compliance import eligibility
from apps.compliance.models import AnnualCycle
from apps.core import events, pii, storage
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.core.models import EventLog, RegulatoryRule
from apps.fleet import documents
from apps.fleet.models import BlueBook, QrToken, Registration
from apps.workflow import approvals, fitness, issuance, services
from apps.workflow.models import Application
from apps.workflow.tests.factories import approve_garage
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    pass_fitness,
    person,
    submitted,
    verify_docs,
    world,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    from datetime import timedelta

    from django.utils import timezone

    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            timezone.now() + timedelta(minutes=5),
        ),
    )
    return objects


def approved(world, person, django_capture_on_commit_callbacks, *, kind="NEW", owner=None):
    """An application walked through its chain to the CRO's approval (the issuance trigger).
    W5.1 order: fitness fee and booking, inspection, countersign, registration fee, DSCC
    verification, final approval."""
    from apps.workflow import simulation

    r, i, t, a = (
        person("verification_officer"),
        person("police_inspector"),
        person("police_countersigner"),
        person("cro"),
    )
    with django_capture_on_commit_callbacks(execute=True):
        if owner is None:
            app = submitted(world, kind)
        else:  # the same owner applies again (limit tests)
            filled = world.fill(
                world.draft(kind), owner={"mode": "existing", "person_id": str(owner.pk)}
            )
            app = approve_garage(services.submit_application(actor=world.actor, application=filled))
        app = simulation.advance(app, world.actor)
    verify_docs(app)
    # the W5.1 stage chain (NEW) has payment steps; other types still run the older officer chain
    stage_chain = app.workflow_steps.filter(stage_kind="PAYMENT").exists()
    with django_capture_on_commit_callbacks(execute=True):
        if stage_chain:  # police first, then the registration fee, then DSCC verification
            assert open_task(app, "verification_officer") is None
            cert = pass_fitness(app, i)
            approvals.approve(actor=i, task=open_task(app, "police_inspector"))
            fitness.countersign_and_approve(actor=t, task=open_task(app, "police_countersigner"))
            app = simulation.advance(app, world.actor)
            assert app.state == "UNDER_DSCC_VERIFICATION"
            approvals.approve(actor=r, task=open_task(app, "verification_officer"))
        else:  # the older chain: verification first, then the police
            approvals.approve(actor=r, task=open_task(app, "verification_officer"))
            cert = pass_fitness(app, i)
            approvals.approve(actor=i, task=open_task(app, "police_inspector"))
            fitness.countersign_and_approve(actor=t, task=open_task(app, "police_countersigner"))
        app.refresh_from_db()
        assert app.state == "AWAITING_FINAL_APPROVAL"
        approvals.approve(actor=a, task=open_task(app, "cro"))
    app.refresh_from_db()
    assert app.state in {"REGISTERED", "READY_FOR_COLLECTION"}
    return app, cert


def test_approval_issues_the_registration_with_every_part(
    world, person, django_capture_on_commit_callbacks
):
    app, cert = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    assert reg is not None
    assert reg.registration_no.startswith("DSCC-ER-") and len(reg.registration_no) == len(
        "DSCC-ER-2026-000001"
    )
    assert reg.plate_no_bn == "ঢাকা দক্ষিণ-গ-০১-০০০০১" and reg.plate_no_en == "Dhaka South-GA-01-00001"
    assert reg.status == "ACTIVE" and reg.plate_serial == 1 and reg.area_code_bn == "গ"
    today = date.today()
    assert reg.first_registered_on == reg.valid_from == today
    assert reg.valid_until == reg.economic_life_end  # 12 years each, capped at the economic life
    assert reg.valid_until.year == today.year + 12 and (reg.valid_until - today).days > 4300
    app.refresh_from_db()
    assert app.state == "READY_FOR_COLLECTION" and app.registration_id == reg.pk
    vehicle = reg.vehicle
    vehicle.refresh_from_db()
    assert vehicle.status == "REGISTERED" and vehicle.op_zone == world.zone
    assert reg.status_history.get().to_status == "ACTIVE"
    cycle = AnnualCycle.objects.get(registration=reg)
    assert cycle.cycle_no == 1 and cycle.status == "COMPLIANT" and cycle.fitness_certificate == cert
    assert cycle.period_start == today and cycle.period_end.year == today.year + 1
    token = QrToken.objects.get(registration=reg)
    assert token.revoked_at is None and len(token.token) == 22
    assert token.target_type == "VEHICLE" and token.target_id == reg.vehicle_id
    assert not hasattr(token, "signature")  # R2.2/W0.2: no signature in the link or the table
    book = BlueBook.objects.get(registration=reg)
    assert (
        book.blue_book_no.startswith("BB-")
        and book.snapshot["registration"]["registration_no"] == reg.registration_no
    )
    assert {"registration.issued"} <= set(EventLog.objects.values_list("code", flat=True))
    assert app.events.filter(event="ISSUED").exists()


def test_issuing_twice_returns_the_same_registration(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    first = issuance.issue_registration(application_id=app.pk)
    again = issuance.issue_registration(application_id=app.pk)
    assert again.pk == first.pk and Registration.objects.count() == 1
    # X3.1: the manufacturer's licence has its own QR (target LICENCE); the plate has one
    assert QrToken.objects.filter(target_type="VEHICLE").count() == 1


def test_an_application_that_is_not_approved_is_not_issued(world):
    app = submitted(world)
    with pytest.raises(BusinessRuleError) as e:
        issuance.issue_registration(application_id=app.pk)
    assert e.value.code == "ISSUANCE_NOT_APPROVED" and not Registration.objects.exists()


def test_other_application_types_are_left_for_p3_5(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    Application.objects.filter(pk=app.pk).update(type="TRANSFER")
    assert issuance.issue_registration(application_id=app.pk) is None


def test_a_failure_after_the_registration_insert_rolls_everything_back(
    world, person, django_capture_on_commit_callbacks, monkeypatch
):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)

    def boom(**kw):
        raise RuntimeError("cycle failed")

    with monkeypatch.context() as failing:
        failing.setattr("apps.compliance.services.create_first_cycle", boom)
        with pytest.raises(RuntimeError):
            issuance.issue_registration(application_id=app.pk)
        # the subscriber wrapper swallows the error and announces it; the app stays APPROVED
        assert issuance.issue_for_application(app.pk) is None
    app.refresh_from_db()
    assert app.state == "REGISTERED" and app.registration_id is None
    # (X3.1: the manufacturer's licence keeps its own LICENCE token; no plate token is left)
    assert not Registration.objects.exists()
    assert not QrToken.objects.filter(target_type="VEHICLE").exists()
    assert not BlueBook.objects.exists()
    app.vehicle.refresh_from_db()
    assert app.vehicle.status != "REGISTERED"
    assert "issuance.failed" in EventLog.objects.values_list("code", flat=True)
    assert issuance.issue_registration(application_id=app.pk) is not None  # retry succeeds
    # the serial of the rolled-back attempt was given back: still 0001
    assert Registration.objects.get().plate_serial == 1


def test_dates_use_the_rule_of_the_issue_day_and_cap_at_the_economic_life():
    with time_machine.travel("2026-10-30 10:00:00+06:00", tick=False):  # 5-year rule still applies
        valid_until, life_end = issuance._dates(date(2026, 10, 30))
    assert valid_until == date(2031, 10, 29) and life_end == date(2038, 10, 29)
    valid_until, life_end = issuance._dates(date(2026, 11, 1))  # amended: 12 years
    assert valid_until == life_end == date(2038, 10, 31)
    valid_until, life_end = issuance._dates(date(2028, 2, 29))  # leap-day issue date
    assert valid_until == life_end == date(2040, 2, 28)  # 2040 is a leap year too


def test_the_cap_applies_when_the_economic_life_is_shorter_than_the_validity():
    RegulatoryRule.objects.filter(code="ECONOMIC_LIFE_YEARS").update(effective_to=date(2026, 11, 2))
    RegulatoryRule.objects.create(
        code="ECONOMIC_LIFE_YEARS", value=10, effective_from=date(2026, 11, 2)
    )
    valid_until, life_end = issuance._dates(date(2026, 11, 5))
    assert life_end == date(2036, 11, 4) and valid_until == life_end


def test_cycle_one_is_open_when_no_certificate_covers_the_start(
    world, person, django_capture_on_commit_callbacks
):
    app, cert = approved(world, person, django_capture_on_commit_callbacks)
    from apps.compliance.models import FitnessCertificate

    FitnessCertificate.objects.filter(pk=cert.pk).update(status="REVOKED")
    reg = issuance.issue_registration(application_id=app.pk)
    cycle = AnnualCycle.objects.get(registration=reg)
    assert cycle.status == "OPEN" and cycle.fitness_certificate is None


def test_two_vehicles_in_the_same_zone_get_serials_one_and_two(
    world, person, django_capture_on_commit_callbacks
):
    first, _ = approved(world, person, django_capture_on_commit_callbacks)
    second, _ = approved(world, person, django_capture_on_commit_callbacks)
    a = issuance.issue_registration(application_id=first.pk)
    b = issuance.issue_registration(application_id=second.pk)
    assert (a.plate_serial, b.plate_serial) == (1, 2)
    assert a.plate_no_en.endswith("-00001") and b.plate_no_en.endswith("-00002")
    assert a.registration_no != b.registration_no


@pytest.mark.django_db(transaction=True)
def test_concurrent_issuance_never_duplicates_a_serial(
    world, person, django_capture_on_commit_callbacks
):
    apps_ = [approved(world, person, django_capture_on_commit_callbacks)[0] for _ in range(2)]
    results: list[int] = []
    errors: list[Exception] = []

    def go(app_id):
        try:
            results.append(issuance.issue_registration(application_id=app_id).plate_serial)
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
        finally:
            connection.close()

    # Celery's "join will block" flag is process-wide, so eager tasks must not run in two threads at
    # once: the documents subscriber is switched off here (its own test covers it).
    events.unregister("registration.issued", issuance.on_registration_issued)
    threads = [threading.Thread(target=go, args=(a.pk,)) for a in apps_]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    events.subscriber("registration.issued", asynchronous=True)(issuance.on_registration_issued)
    assert not errors and sorted(results) == [1, 2]


def test_documents_are_generated_after_issue_and_regenerated_on_demand(
    world, person, django_capture_on_commit_callbacks, object_store, monkeypatch
):
    app, cert = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    # a PDF error leaves the registration intact and is announced

    def broken(*args, **kwargs):
        raise RuntimeError("pdf")

    with monkeypatch.context() as broken_pdfs:
        broken_pdfs.setattr(documents, "render_blue_book", broken)
        issuance.generate_documents(reg.pk)
    reg.refresh_from_db()
    assert Registration.objects.filter(pk=reg.pk).exists() and reg.status == "ACTIVE"
    assert "issuance.documents_failed" in EventLog.objects.values_list("code", flat=True)
    assert reg.blue_books.get().file_id is None
    issuance.regenerate_documents(registration=reg)
    book = reg.blue_books.get()
    assert book.file_id and not book.plate_file_id  # the plate is printed on request (R5.2)

    def text(file):
        return " ".join(
            " ".join(p.extract_text().split())
            for p in PdfReader(io.BytesIO(object_store[file.object_key])).pages
        )

    # X2.4: Bangla only; the stored codes and the Bangla digits are what the PDF text can prove
    assert reg.registration_no in text(book.file) and book.blue_book_no in text(book.file)
    assert "Blue Book" not in text(book.file)
    # X2.1 (ADR-X01): the owner's NID and mobile in full on the PDF; the stored snapshot keeps
    # the NID sealed (encrypted at rest)
    owner = reg.owner_person
    assert bn_digits(pii.plain_nid(owner)) in text(book.file).replace(" ", "")
    assert bn_digits(owner.mobile) in text(book.file) and "•" not in text(book.file)
    assert pii.plain_nid(owner) not in str(book.snapshot) and book.snapshot["owner"]["nid_sealed"]
    assert "Garage and charging" not in text(book.file) and book.snapshot["garage"][
        "garage_no"
    ] in text(book.file)
    cert.refresh_from_db()
    cert_text = text(cert.file)
    # back-filled on the fitness certificate (the cell may wrap at a dash, so ignore spaces)
    assert reg.registration_no in cert_text.replace(" ", "")


def test_reissuing_the_qr_revokes_the_old_token(world, person, django_capture_on_commit_callbacks):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    old = QrToken.objects.get(registration=reg)
    new = issuance.reissue_qr(registration=reg, reason="plate lost", actor=world.actor)
    old.refresh_from_db()
    assert old.revoked_at and old.revoke_reason == "plate lost" and new.token != old.token
    assert QrToken.objects.filter(registration=reg, revoked_at__isnull=True).count() == 1
    with pytest.raises(BusinessRuleError):
        issuance.reissue_qr(registration=reg, reason=" ", actor=world.actor)


def test_eligibility_follows_the_registration_and_the_fitness_certificate(
    world, person, django_capture_on_commit_callbacks
):
    app, cert = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    assert eligibility.eligibility(reg).eligible
    from apps.compliance.models import AnnualCycle as Cycle
    from apps.compliance.models import FitnessCertificate

    Cycle.objects.filter(registration=reg).update(status="OVERDUE")
    assert eligibility.eligibility(reg).reasons == [eligibility.CYCLE_OVERDUE]
    Cycle.objects.filter(registration=reg).update(status="COMPLIANT")
    FitnessCertificate.objects.filter(pk=cert.pk).update(status="EXPIRED")
    assert eligibility.eligibility(reg).reasons == [eligibility.NO_FITNESS]
    FitnessCertificate.objects.filter(pk=cert.pk).update(status="VALID")
    Registration.objects.filter(pk=reg.pk).update(status="SUSPENDED")
    reg.refresh_from_db()
    assert eligibility.eligibility(reg).reasons == [eligibility.NOT_ACTIVE]
    Registration.objects.filter(pk=reg.pk).update(status="ACTIVE")
    reg.refresh_from_db()
    late = date(reg.valid_until.year + 1, 1, 1)
    assert set(eligibility.eligibility(reg, late).reasons) >= {
        eligibility.OUT_OF_DATES,
        eligibility.ECONOMIC_LIFE_OVER,
    }


def test_a_zone_area_code_cannot_change_once_a_registration_uses_it(
    world, person, django_capture_on_commit_callbacks
):
    from apps.geo import services as geo_services

    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    assert not geo_services.area_code_in_use(world.zone)
    issuance.issue_registration(application_id=app.pk)
    assert geo_services.area_code_in_use(world.zone)
    with pytest.raises(BusinessRuleError):
        geo_services.update_op_zone(
            actor=world.actor, zone=world.zone, changes={"area_code_bn": "ঘ"}
        )


@pytest.mark.automatic_issuance
def test_the_approved_event_issues_the_registration_through_the_subscriber(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = approved(
        world, person, django_capture_on_commit_callbacks
    )  # Celery runs eagerly in tests
    app.refresh_from_db()
    assert app.state == "READY_FOR_COLLECTION"
    reg = Registration.objects.get(application_id=app.pk)
    assert reg.plate_no_en.endswith("-00001") and reg.blue_books.get().file_id  # documents followed


def test_the_ward_digits_come_from_the_applications_registration_area_and_the_serial_is_global(
    world, person, django_capture_on_commit_callbacks
):
    """R5.1: ward 12 gives ``-12-`` and one serial counts every registration of DSCC."""
    from apps.fleet.tests.factories import make_ward

    first, _ = approved(world, person, django_capture_on_commit_callbacks)
    second, _ = approved(world, person, django_capture_on_commit_callbacks)
    Application.objects.filter(pk=first.pk).update(
        registration_ward=make_ward(12, world.zone, 90.50, 23.80)
    )
    a = issuance.issue_registration(application_id=first.pk)
    b = issuance.issue_registration(application_id=second.pk)
    assert a.plate_no_en == "Dhaka South-GA-12-00001"
    assert a.plate_no_bn == "ঢাকা দক্ষিণ-গ-১২-০০০০১"
    assert b.plate_no_en.endswith("-00002") and b.plate_serial == 2
    from apps.fleet import numbering_format

    numbering_format.save_format(
        actor=world.actor, data={"separator": "/", "use_city_prefix": False}
    )
    c, _ = approved(world, person, django_capture_on_commit_callbacks)
    third = issuance.issue_registration(application_id=c.pk)
    assert third.plate_no_en.startswith("GA/") and third.plate_no_en.endswith("/00003")
    a.refresh_from_db()
    assert a.plate_no_en == "Dhaka South-GA-12-00001"  # an issued number never changes
