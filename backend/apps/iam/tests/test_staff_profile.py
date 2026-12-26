"""R2.1: staff profile (self vs admin), postings, signature, signatory setting, Keycloak email."""

import io
from datetime import date

import pytest
from PIL import Image
from rest_framework.test import APIClient

from apps.core import pii, storage
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog, File
from apps.iam import signatory
from apps.iam.models import Office, Posting, StaffProfile
from apps.iam.services import profiles as svc

pytestmark = pytest.mark.django_db


def png(width=400, height=120) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def store(monkeypatch):
    """Object-store reads return the PNG registered for a key."""
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(storage, "read_object", lambda key, max_bytes: objects[key])

    def make(purpose, *, uploader, data=None, mime="image/png", size=None):
        data = data if data is not None else png()
        key = f"t/{len(objects)}.png"
        objects[key] = data
        return File.objects.create(
            bucket="b",
            object_key=key,
            original_name="x.png",
            mime_type=mime,
            size_bytes=size if size is not None else len(data),
            sha256="0" * 64,
            purpose=purpose,
            uploaded_by=uploader,
        )

    return make


def test_staff_edits_only_basic_fields_of_their_own_profile(make_actor, kc):
    clerk = make_actor("data_entry_operator")
    svc.update_profile(
        actor=clerk,
        user=clerk,
        changes={"phone": "01711111111", "emergency_contact_name": "Mother"},
    )
    clerk.refresh_from_db()
    assert clerk.phone == "01711111111"
    assert clerk.staff_profile.emergency_contact_name == "Mother"
    for forbidden in ({"designation_en": "Boss"}, {"employee_id": "E1"}, {"nid": "9991234567"}):
        with pytest.raises(BusinessRuleError) as e:
            svc.update_profile(actor=clerk, user=clerk, changes=forbidden)
        assert e.value.code == "STAFF_FIELD_FORBIDDEN"


def test_staff_cannot_edit_somebody_elses_profile(make_actor, kc):
    a, b = make_actor("data_entry_operator"), make_actor("data_entry_operator")
    with pytest.raises(BusinessRuleError) as e:
        svc.update_profile(actor=a, user=b, changes={"phone": "01711111111"})
    assert e.value.code == "STAFF_FIELD_FORBIDDEN"


def test_admin_edits_everything_and_the_nid_is_stored_protected(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    svc.update_profile(
        actor=admin,
        user=clerk,
        changes={
            "employee_id": "EMP-7",
            "designation_en": "Revenue Inspector",
            "blood_group": "O+",
            "joining_date": date(2020, 1, 5),
            "nid": "9991234567",
        },
    )
    clerk.refresh_from_db()
    p = clerk.staff_profile
    assert clerk.designation_en == "Revenue Inspector" and p.employee_id == "EMP-7"
    assert p.nid_last4 == "4567" and p.nid_hash and bytes(p.nid_encrypted) != b"9991234567"
    row = AuditLog.objects.filter(entity="iam.staff_profile").latest("at")
    assert "9991234567" not in str(row.after) and "9991234567" not in str(row.before)


def test_employee_id_is_unique(make_actor, kc):
    admin, a, b = (
        make_actor("dscc_admin"),
        make_actor("data_entry_operator"),
        make_actor("data_entry_operator"),
    )
    svc.update_profile(actor=admin, user=a, changes={"employee_id": "E-1"})
    with pytest.raises(ConflictError) as e:
        svc.update_profile(actor=admin, user=b, changes={"employee_id": "E-1"})
    assert e.value.code == "EMPLOYEE_ID_EXISTS"


def test_email_change_goes_to_keycloak_and_asks_for_verification(make_actor, kc):
    clerk = make_actor("data_entry_operator")
    svc.update_profile(actor=clerk, user=clerk, changes={"email": "New.Mail@Example.com"})
    clerk.refresh_from_db()
    assert clerk.email == "new.mail@example.com"
    assert kc.call("change_email")[1] == (clerk.keycloak_sub, "new.mail@example.com")
    assert kc.call("execute_actions_email")[1][1] == ["VERIFY_EMAIL"]


def test_email_of_another_account_is_refused_before_keycloak(make_actor, kc):
    a, b = make_actor("data_entry_operator"), make_actor("data_entry_operator")
    with pytest.raises(ConflictError):
        svc.update_profile(actor=a, user=a, changes={"email": b.email})
    assert "change_email" not in kc.names()


def test_own_photo_yes_signature_never_for_self(make_actor, kc, store):
    clerk = make_actor("data_entry_operator")
    photo = store(FilePurpose.STAFF_PHOTO, uploader=clerk, mime="image/jpeg")
    assert svc.set_photo(actor=clerk, user=clerk, file_id=photo.pk).photo_file_id == photo.pk
    sig = store(FilePurpose.STAFF_SIGNATURE, uploader=clerk)
    with pytest.raises(BusinessRuleError) as e:
        svc.set_signature(actor=clerk, user=clerk, file_id=sig.pk)
    assert e.value.code == "STAFF_FIELD_FORBIDDEN"
    other = make_actor("data_entry_operator")
    with pytest.raises(BusinessRuleError):
        svc.set_photo(actor=clerk, user=other, file_id=photo.pk)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mime": "image/jpeg"},
        {"size": 600 * 1024},
        {"data": png(100, 50)},
        {"data": png(2000, 100)},
        {"data": b"not an image"},
    ],
)
def test_signature_validation(make_actor, kc, store, kwargs):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    f = store(FilePurpose.STAFF_SIGNATURE, uploader=admin, **kwargs)
    with pytest.raises(BusinessRuleError) as e:
        svc.set_signature(actor=admin, user=clerk, file_id=f.pk)
    assert e.value.code == "SIGNATURE_INVALID"


def test_postings_close_the_previous_one_and_update_the_user(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    hq = Office.objects.get(code="HQ")
    other = Office.objects.exclude(code="HQ").first()
    assert other is not None
    svc.add_posting(
        actor=admin, user=clerk, office_id=hq.pk, from_date=date(2024, 1, 1), designation_en="Clerk"
    )
    svc.add_posting(
        actor=admin,
        user=clerk,
        office_id=other.pk,
        from_date=date(2025, 6, 1),
        designation_en="Senior Clerk",
        order_no="ORD-9",
    )
    first, second = Posting.objects.order_by("from_date")
    assert first.to_date == date(2025, 5, 31) and second.to_date is None
    clerk.refresh_from_db()
    assert clerk.posting_office == other and clerk.designation_en == "Senior Clerk"
    with pytest.raises(BusinessRuleError) as e:
        svc.add_posting(
            actor=admin,
            user=clerk,
            office_id=hq.pk,
            from_date=date(2026, 1, 1),
            to_date=date(2025, 1, 1),
        )
    assert e.value.code == "POSTING_DATES_INVALID"
    with pytest.raises(BusinessRuleError):
        svc.add_posting(actor=clerk, user=clerk, office_id=hq.pk, from_date=date(2026, 1, 1))


def test_signatory_needs_a_signature_and_blocks_its_removal(make_actor, kc, store):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    with pytest.raises(BusinessRuleError) as e:
        signatory.save(actor=admin, data={"card": clerk.pk})
    assert e.value.code == "SIGNATORY_NO_SIGNATURE"
    sig = store(FilePurpose.STAFF_SIGNATURE, uploader=admin)
    svc.set_signature(actor=admin, user=clerk, file_id=sig.pk)
    out = signatory.save(actor=admin, data={"card": clerk.pk, "title_bn": "প্রধান"})
    assert out["card"]["user_id"] == str(clerk.pk) and out["title_bn"] == "প্রধান"
    card = signatory.resolve("card")
    assert card is not None and card["signature_file"] == str(sig.pk)
    assert signatory.resolve("plate") is None
    with pytest.raises(BusinessRuleError) as e:
        svc.clear_signature(actor=admin, user=clerk)
    assert e.value.code == "SIGNATORY_IN_USE"
    signatory.save(actor=admin, data={"card": None})
    assert svc.clear_signature(actor=admin, user=clerk).signature_file_id is None


def test_signatory_defaults_are_the_agreed_title_and_office(rbac):
    cur = signatory.current()
    assert cur["title_bn"] == "প্রধান রাজস্ব কর্মকর্তা"
    assert cur["office_bn"] == "ঢাকা দক্ষিণ সিটি কর্পোরেশন"


# ------------------------------------------------------------------ API


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_api_self_and_admin_paths(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    me = api(clerk)
    assert me.get("/api/v1/iam/me/profile/").status_code == 200
    ok = me.patch("/api/v1/iam/me/profile/", {"phone": "01712345678"}, format="json")
    assert ok.status_code == 200 and ok.json()["phone"] == "01712345678"
    # a number no SMS can reach is refused (B-138)
    assert me.patch("/api/v1/iam/me/profile/", {"phone": "12345"}, format="json").status_code == 400
    no = me.patch("/api/v1/iam/me/profile/", {"designation_en": "Boss"}, format="json")
    assert no.status_code == 422 and no.json()["code"] == "STAFF_FIELD_FORBIDDEN"
    # the admin endpoint is closed to the clerk and open to the admin
    assert me.patch(f"/api/v1/iam/users/{clerk.pk}/profile/", {}, format="json").status_code == 403
    done = api(admin).patch(
        f"/api/v1/iam/users/{clerk.pk}/profile/", {"designation_en": "Boss"}, format="json"
    )
    assert done.status_code == 200 and done.json()["designation_en"] == "Boss"
    assert "nid_masked" not in done.json()
    assert done.json()["nid"] == pii.plain_nid(clerk.staff_profile)  # in full (ADR-X01)
    assert "nid_encrypted" not in done.json()


def test_api_signatory_and_postings(make_actor, kc, store):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    hq = Office.objects.get(code="HQ")
    c = api(admin)
    r = c.post(
        f"/api/v1/iam/users/{clerk.pk}/postings/",
        {"office_id": str(hq.pk), "from_date": "2025-01-01", "designation_en": "Clerk"},
        format="json",
    )
    assert r.status_code == 201 and r.json()["office"]["code"] == "HQ"
    sig = store(FilePurpose.STAFF_SIGNATURE, uploader=admin)
    assert (
        c.put(
            f"/api/v1/iam/users/{clerk.pk}/profile/signature/",
            {"file_id": str(sig.pk)},
            format="json",
        ).status_code
        == 200
    )
    s = c.put("/api/v1/iam/signatory/", {"plate": str(clerk.pk)}, format="json")
    assert s.status_code == 200 and s.json()["plate"]["name_bn"] == clerk.full_name_bn
    assert api(clerk).get("/api/v1/iam/signatory/").status_code == 403
    assert api(clerk).put("/api/v1/iam/signatory/", {}, format="json").status_code == 403


def test_profile_is_created_on_first_use_and_only_for_staff(make_actor, kc, django_user_model):
    clerk = make_actor("data_entry_operator")
    assert not StaffProfile.objects.filter(user=clerk).exists()
    assert api(clerk).get("/api/v1/iam/me/profile/").status_code == 200
    assert StaffProfile.objects.filter(user=clerk).exists()
    citizen = django_user_model.objects.create_user("c@x.com", "pw-12345-test", user_type="CITIZEN")
    assert api(citizen).get("/api/v1/iam/me/profile/").status_code == 422
