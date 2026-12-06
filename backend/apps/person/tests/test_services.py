from datetime import date, timedelta

import pytest
import time_machine
from django.test import override_settings
from django.utils import timezone

from apps.core import audit, pii
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.person import selectors, services
from apps.person.enums import DocumentStatus, DocumentType, NidVerifyStatus
from apps.person.tests.factories import fake_nid, make_person, person_kwargs

pytestmark = pytest.mark.django_db
YEAR = timezone.localdate().year


@pytest.fixture
def actor(admin_user):
    return admin_user


def born_years_ago(years, days=0):
    t = timezone.localdate()
    try:
        birthday = t.replace(year=t.year - years)
    except ValueError:  # 29 February, and that year had none
        birthday = date(t.year - years, 2, 28)
    return birthday - timedelta(days=days)


def make_file(purpose="PERSON_DOC"):
    from apps.core.models import File

    n = File.objects.count() + 1
    return File.objects.create(
        bucket="b",
        object_key=f"person/{n}.pdf",
        original_name="x.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose=purpose,
    )


# ---------------------------------------------------------------- create / duplicate


def test_create_stores_only_ciphertext_hash_and_last4(actor):
    p = make_person(actor, nid="৯৯৯১২৩৪৫৬৭")  # Bangla digits
    assert p.nid_last4 == "4567" and p.nid_hash == pii.nid_hash("9991234567")
    stored = bytes(p.nid_encrypted)
    assert b"9991234567" not in stored and pii.decrypt(stored) == "9991234567"
    p.refresh_from_db()
    assert not hasattr(p, "nid")  # no plain-NID property: ``pii.plain_nid`` decrypts on demand
    assert pii.plain_nid(p) == "9991234567"
    row = AuditLog.objects.get(entity="person.person", action=AuditAction.CREATE)
    # the audit row keeps the NID sealed (encrypted at rest) and the viewer opens it (ADR-X01)
    assert "9991234567" not in str(row.after) and row.after["nid_last4"] == "4567"
    assert audit.open_sealed(row.after)["nid"] == "9991234567"
    assert row.after["mobile"] == "01712344521"  # personal data in full


def test_the_same_nid_again_is_a_409_with_the_existing_person(actor):
    p = make_person(actor, nid="9991234567")
    with pytest.raises(ConflictError) as e:
        make_person(actor, nid="৯৯৯-১২৩৪-৫৬৭", name_bn="অন্য")
    assert e.value.code == "PERSON_EXISTS" and e.value.status_code == 409
    assert e.value.data == {"person_id": str(p.pk), "name_bn": p.name_bn}
    assert "9991234567" not in str(e.value.data) + e.value.message_en


def test_invalid_nid_and_unknown_field(actor):
    with pytest.raises(BusinessRuleError) as e:
        make_person(actor, nid="12345")
    assert e.value.code == "NID_INVALID_FORMAT"
    with pytest.raises(TypeError):
        services.create_person(actor=actor, **person_kwargs(), nid_plain="x")


def test_age_on_counts_completed_years_including_leap_day():
    from apps.person.models import Person

    p = Person(date_of_birth=date(2000, 2, 29))
    assert p.age_on(date(2018, 2, 28)) == 17 and p.age_on(date(2018, 3, 1)) == 18
    assert p.age_on(date(2020, 2, 29)) == 20


# ---------------------------------------------------------------- update


def test_update_details_audited_and_nid_change_needs_a_reason(actor):
    p = make_person(actor)
    p2 = services.update_person(actor=actor, person=p, occupation="Driver", mobile="01812345678")
    assert p2.occupation == "Driver"
    row = AuditLog.objects.filter(entity="person.person", action=AuditAction.UPDATE).latest("at")
    assert row.before["occupation"] == "" and row.after["occupation"] == "Driver"
    new = fake_nid()
    with pytest.raises(BusinessRuleError) as e:
        services.update_person(actor=actor, person=p, nid=new)
    assert e.value.code == "NID_CHANGE_REASON_REQUIRED"
    services.update_person(actor=actor, person=p, nid=new, reason="Corrected from NID copy")
    p.refresh_from_db()
    assert p.nid_hash == pii.nid_hash(new) and p.nid_last4 == new[-4:]
    assert p.nid_verify_status == NidVerifyStatus.UNVERIFIED
    last = AuditLog.objects.filter(entity="person.person", action=AuditAction.UPDATE).latest("at")
    assert last.after["nid_changed"] is True and new not in str(last.before) + str(last.after)


def test_changing_to_an_nid_that_belongs_to_someone_else_is_refused(actor):
    a, b = make_person(actor), make_person(actor)
    nid_a = pii.decrypt(bytes(a.nid_encrypted))
    with pytest.raises(ConflictError):
        services.update_person(actor=actor, person=b, nid=nid_a, reason="oops duplicate")
    services.update_person(actor=actor, person=a, nid=nid_a)  # same NID, no reason needed


# ---------------------------------------------------------------- profiles & numbering


def test_owner_and_driver_numbers_are_assigned_at_once_and_idempotent(actor):
    p = make_person(actor, as_owner=True, as_driver=True)
    assert p.owner_profile.owner_no == f"OWN-{YEAR}-000001"
    assert p.driver_profile.driver_no == f"DSCC-DRV-{YEAR}-000001"
    again = services.ensure_driver_profile(actor=actor, person=p)
    assert again.pk == p.driver_profile.pk
    q = make_person(actor, as_driver=True)
    assert q.driver_profile.driver_no == f"DSCC-DRV-{YEAR}-000002"
    assert AuditLog.objects.filter(entity="person.driver_profile").count() == 2


def test_age_limits_come_from_the_rules(actor):
    young_owner = born_years_ago(18, days=-1)  # turns 18 tomorrow
    p = make_person(actor, date_of_birth=young_owner)
    with pytest.raises(BusinessRuleError) as e:
        services.ensure_owner_profile(actor=actor, person=p)
    assert e.value.code == "PERSON_TOO_YOUNG_OWNER"
    with pytest.raises(BusinessRuleError) as e:
        services.ensure_driver_profile(actor=actor, person=p)
    assert e.value.code == "PERSON_TOO_YOUNG_DRIVER"
    ok = make_person(actor, date_of_birth=born_years_ago(18))
    assert services.ensure_owner_profile(actor=actor, person=ok).owner_no
    # the limit is read from the rule table, not code
    from apps.core.models import RegulatoryRule

    RegulatoryRule.objects.filter(code="MIN_DRIVER_AGE").update(value=30)
    from django.core.cache import cache

    cache.clear()
    with pytest.raises(BusinessRuleError):
        services.ensure_driver_profile(actor=actor, person=ok)


@pytest.mark.parametrize(
    "today", ["2026-11-28", "2026-11-29", "2026-11-30", "2026-12-31", "2028-02-29", "2028-03-01"]
)
def test_the_age_limit_is_exact_at_month_ends(actor, today):
    with time_machine.travel(f"{today} 12:00:00+06:00", tick=False):
        young = make_person(actor, date_of_birth=born_years_ago(18, days=-1))
        with pytest.raises(BusinessRuleError):
            services.ensure_owner_profile(actor=actor, person=young)
        of_age = make_person(actor, date_of_birth=born_years_ago(18))
        assert services.ensure_owner_profile(actor=actor, person=of_age).owner_no


def test_a_failed_profile_rolls_back_the_person(actor):
    from apps.person.models import Person

    with pytest.raises(BusinessRuleError):
        make_person(actor, date_of_birth=born_years_ago(10), as_owner=True)
    assert Person.objects.count() == 0


def test_update_driver_profile(actor):
    p = make_person(actor, as_driver=True)
    d = services.update_driver_profile(
        actor=actor, person=p, blood_group="O+", brta_licence_no="L-1"
    )
    assert d.blood_group == "O+"
    with pytest.raises(TypeError):
        services.update_driver_profile(actor=actor, person=p, driver_no="X")
    with pytest.raises(BusinessRuleError):
        services.update_driver_profile(actor=actor, person=make_person(actor), blood_group="A+")


# ---------------------------------------------------------------- documents, training


def test_documents_and_training(actor):
    p = make_person(actor, as_driver=True)
    doc = services.add_document(actor=actor, person=p, doc_type="NID_COPY", file_id=make_file().pk)
    assert doc.status == DocumentStatus.PENDING
    with pytest.raises(BusinessRuleError):
        services.add_document(
            actor=actor, person=p, doc_type="PHOTO", file_id=make_file("OTHER").pk
        )
    services.verify_document(actor=actor, document=doc, status="VERIFIED", remarks="ok")
    doc.refresh_from_db()
    assert doc.status == "VERIFIED" and doc.verified_by == actor
    with pytest.raises(ValueError):
        services.verify_document(actor=actor, document=doc, status="PENDING")
    rec = services.add_training_record(
        actor=actor, person=p, provider="DSCC", course="Safe driving", completed_on=date(2026, 1, 5)
    )
    assert rec.course == "Safe driving"
    p.driver_profile.refresh_from_db()
    assert p.driver_profile.training_status == "COMPLETED"


# ---------------------------------------------------------------- NID verification


def test_manual_verification_needs_a_verified_nid_copy(actor):
    p = make_person(actor)
    with pytest.raises(BusinessRuleError) as e:
        services.verify_nid(actor=actor, person=p)
    assert e.value.code == "NID_COPY_REQUIRED"
    doc = services.add_document(
        actor=actor, person=p, doc_type=DocumentType.NID_COPY, file_id=make_file().pk
    )
    with pytest.raises(BusinessRuleError):
        services.verify_nid(actor=actor, person=p)  # copy not verified yet
    services.verify_document(actor=actor, document=doc, status="VERIFIED")
    out = services.verify_nid(actor=actor, person=p)
    assert out.nid_verify_status == NidVerifyStatus.MANUAL_VERIFIED and out.nid_verified_by == actor


def test_off_mode_refuses_and_api_mode_uses_the_mock(actor):
    p = make_person(actor)
    with override_settings(NID_VERIFY_MODE="off"), pytest.raises(BusinessRuleError) as e:
        services.verify_nid(actor=actor, person=p)
    assert e.value.code == "NID_VERIFY_DISABLED"
    with override_settings(NID_VERIFY_MODE="api"):
        assert services.verify_nid(actor=actor, person=p).nid_verify_status == "API_VERIFIED"
        bad = make_person(actor, nid="9991230000")
        assert services.verify_nid(actor=actor, person=bad).nid_verify_status == "FAILED"
    with override_settings(NID_VERIFY_MODE="nonsense"), pytest.raises(BusinessRuleError):
        services.verify_nid(actor=actor, person=p)  # unknown mode behaves as manual


# ---------------------------------------------------------------- selectors


def test_lookup_and_search(actor):
    a = make_person(
        actor,
        nid="9991234567",
        name_bn="করিম আলী",
        name_en="KARIM ALI",
        mobile="01711111111",
        as_owner=True,
        as_driver=True,
    )
    b = make_person(actor, name_bn="সালমা", name_en="SALMA", mobile="01822222222")
    assert selectors.lookup_by_nid("৯৯৯১২৩৪৫৬৭") == a
    assert selectors.lookup_by_nid("9991230001") is None
    with pytest.raises(BusinessRuleError):
        selectors.lookup_by_nid("12")
    s = lambda **kw: set(selectors.search_persons(**kw))  # noqa: E731
    assert s(q="করিম") == {a} and s(q="kar") == {a} and s(q="ALI") == {a}
    assert s(q=a.owner_profile.owner_no) == {a} and s(q=a.driver_profile.driver_no.lower()) == {a}
    assert s(q="01822222222") == {b} and s(q="01711111111") == {a}
    assert s(q="4567") == {a}  # last four
    assert s(q="9991234567") == set()  # a full NID is never searched here
    assert s(is_owner=True) == {a} and s(is_owner=False) == {b} and s(is_driver=True) == {a}
    assert s(verify_status="UNVERIFIED") == {a, b} and s(verify_status="FAILED") == set()
    assert s() == {a, b}


def test_a_concurrent_duplicate_becomes_the_same_409(actor, monkeypatch):
    """The unique hash is the backstop when two requests pass the first check together."""
    from apps.person.models import Person

    first = make_person(actor, nid="9991234567")
    real_filter = Person.objects.filter
    calls = {"n": 0}

    def blind_first_check(*a, **kw):
        calls["n"] += 1
        return Person.objects.none() if calls["n"] == 1 else real_filter(*a, **kw)

    monkeypatch.setattr(Person.objects, "filter", blind_first_check)
    with pytest.raises(ConflictError) as e:
        make_person(actor, nid="9991234567")
    assert e.value.data["person_id"] == str(first.pk)


def test_update_driver_and_missing_person_paths(actor):
    p = make_person(actor)
    # no NID change: nothing about the NID is touched
    same = pii.decrypt(bytes(p.nid_encrypted))
    assert services.update_person(actor=actor, person=p, nid=same, name_en="NEW").name_en == "NEW"
    with pytest.raises(TypeError):
        services.update_person(actor=actor, person=p, nid_hash="x")


# ---------------------------------------------------------------- R1.3 structured addresses


def _area(actor, number=None):
    from apps.geo import area_services
    from apps.geo.models import Ward
    from apps.geo.tests.conftest import seeded  # noqa: F401  (documented: needs the seeded wards)

    ward = Ward.objects.order_by("number").first()
    return ward, area_services.save_area(
        actor=actor,
        instance=None,
        data={"ward_id": ward.pk, "name_en": "Addr Para", "name_bn": "অ্যাড পাড়া"},
    )


@pytest.fixture
def seeded_geo(db):
    from django.core.management import call_command

    call_command("seed_rules", verbosity=0)
    call_command("seed_geo", verbosity=0)


def test_structured_present_address_fills_ward_zone_and_text(actor, seeded_geo):
    ward, area = _area(actor)
    p = make_person(actor, present_area=area.pk, present_address_line="House 9")
    assert p.present_area_id == area.pk and p.present_ward == ward
    assert p.present_op_zone == ward.op_zone and not p.present_ward_overridden
    assert "House 9" in p.present_address and "অ্যাড পাড়া" in p.present_address


def test_permanent_address_may_be_outside_but_present_may_not(actor, seeded_geo):
    p = make_person(actor, permanent_is_outside_dscc=True, permanent_outside_text="Cumilla Sadar")
    assert p.permanent_is_outside_dscc and p.permanent_area_id is None
    assert p.permanent_address == "Cumilla Sadar"
    with pytest.raises(BusinessRuleError):
        make_person(actor, present_area=None, present_address_line="x", present_area_other_text="Z")


def test_update_changing_the_ward_sets_the_override_flag(actor, seeded_geo):
    from apps.geo.models import Ward

    ward, area = _area(actor)
    other = Ward.objects.exclude(pk=ward.pk).first()
    p = make_person(actor, present_area=area.pk)
    p = services.update_person(actor=actor, person=p, present_ward=other)
    assert p.present_ward == other and p.present_ward_overridden
    assert p.present_op_zone == ward.op_zone


# ------------------------------------------------------------------ the photo copy (X9.1)


def test_the_photo_of_an_application_is_copied_onto_the_person(actor):
    """The learner permit and the driving licence print the **person's** photo, so the photo of
    the application has to become the person's own photo document (X6.1 audit bug 1).

    The file is the one the applicant **uploaded**: its purpose is ``APPLICATION_DOC``. The copy
    used to go through the public ``add_document`` path, which only accepts a ``PERSON_DOC``
    file — so every real photo raised ``DOCUMENT_NOT_FOUND`` and the permit could never be
    issued (X9.1, ADR-X76)."""
    from apps.core.models import File
    from apps.workflow.models import Application, ApplicationDocument

    person = make_person(actor, name_en="PHOTO OWNER")
    app = Application.objects.create(
        application_no="PHO-2026-000001", type="DRIVING_LICENCE", applicant_person=person
    )
    n = File.objects.count() + 1
    photo = File.objects.create(
        bucket="b",
        object_key=f"person/photo{n}.png",
        original_name="photo.png",
        mime_type="image/png",
        size_bytes=8,
        sha256="0" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=actor,
    )
    ApplicationDocument.objects.create(
        application=app, doc_type="PHOTO", file=photo, status="VERIFIED"
    )

    doc = services.copy_photo_from_application(actor=actor, person=person, application=app)
    assert doc is not None, "the application's photo was never copied onto the person"
    assert doc.doc_type == DocumentType.PHOTO
    assert doc.file_id == photo.pk

    # and it is not copied twice
    assert services.copy_photo_from_application(actor=actor, person=person, application=app) is None


def test_the_photo_copy_refuses_a_rejected_photo(actor):
    """A rejected photo is not copied onto the person: the copy takes the newest photo that was
    **not** rejected."""
    from apps.core.models import File
    from apps.workflow.models import Application, ApplicationDocument

    person = make_person(actor, name_en="REJECTED PHOTO")
    app = Application.objects.create(
        application_no="PHO-2026-000002", type="DRIVING_LICENCE", applicant_person=person
    )
    n = File.objects.count() + 1
    photo = File.objects.create(
        bucket="b",
        object_key=f"person/photo{n}.png",
        original_name="photo.png",
        mime_type="image/png",
        size_bytes=8,
        sha256="0" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=actor,
    )
    ApplicationDocument.objects.create(
        application=app, doc_type="PHOTO", file=photo, status="REJECTED"
    )
    assert services.copy_photo_from_application(actor=actor, person=person, application=app) is None
