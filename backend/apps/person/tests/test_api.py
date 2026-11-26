import pytest
from rest_framework.test import APIClient

from apps.core.enums import AuditAction
from apps.core.models import AuditLog, File
from apps.person import services
from apps.person.tests.factories import make_person, person_kwargs

pytestmark = pytest.mark.django_db
P = "/api/v1/person/"

ALL = (
    "page.owners",
    "page.drivers",
    "person.create",
    "person.edit",
    "person.verify_nid",
    "person.view_full_nid",
    "person.view_mobile",
)


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"p{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes)
        return user

    return make


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def body(**over):
    d = person_kwargs(**over)
    d["date_of_birth"] = d["date_of_birth"].isoformat()
    return d


def pfile(user):
    return File.objects.create(
        bucket="b",
        object_key=f"person/{File.objects.count()}.pdf",
        original_name="nid.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose="PERSON_DOC",
        uploaded_by=user,
    )


def test_create_with_bangla_nid_shows_it_masked_everywhere(staff):
    u = staff(*ALL)
    r = api(u).post(P + "persons/", body(nid="৯৯৯১২৩৪৫৬৭", as_driver=True), format="json")
    assert r.status_code == 201, r.json()
    d = r.json()
    assert d["nid_masked"] == "•••••• 4567" and d["driver_no"].startswith("DSCC-DRV-")
    assert "nid" not in d and "nid_encrypted" not in d and "nid_hash" not in d
    assert d["mobile"] == "01712344521"  # viewer holds person.view_mobile
    lst = api(u).get(P + "persons/").json()["results"][0]
    assert lst["nid_masked"] == "•••••• 4567" and "9991234567" not in str(lst)


def test_duplicate_is_409_with_the_existing_person(staff):
    u = staff(*ALL)
    first = api(u).post(P + "persons/", body(nid="9991234567"), format="json").json()
    r = api(u).post(P + "persons/", body(nid="9991234567"), format="json")
    assert r.status_code == 409
    j = r.json()
    assert j["code"] == "PERSON_EXISTS" and j["data"]["person_id"] == first["id"]
    assert j["data"]["nid_masked"] == "•••••• 4567" and "9991234567" not in str(j)


def test_invalid_nid_and_validation_errors(staff):
    u = staff(*ALL)
    r = api(u).post(P + "persons/", body(nid="12345"), format="json")
    assert r.status_code == 422 and r.json()["code"] == "NID_INVALID_FORMAT"
    assert r.json()["message_bn"]
    assert api(u).post(P + "persons/", {"nid": "9991234567"}, format="json").status_code == 400


def test_lookup_is_a_post_and_returns_200_or_404(staff):
    u = staff(*ALL)
    p = make_person(u, nid="9991234567")
    r = api(u).post(P + "persons/lookup/", {"nid": "৯৯৯১২৩৪৫৬৭"}, format="json")
    assert r.status_code == 200 and r.json()["id"] == str(p.pk)
    miss = api(u).post(P + "persons/lookup/", {"nid": "9991230001"}, format="json")
    assert miss.status_code == 404 and miss.json()["code"] == "PERSON_NOT_FOUND"
    assert api(u).get(P + "persons/lookup/").status_code in (403, 404, 405)  # GET is never served
    assert api(u).post(P + "persons/lookup/", {"nid": "12"}, format="json").status_code == 422


def test_search_filters_and_pagination(staff):
    u = staff(*ALL)
    a = make_person(u, name_bn="করিম আলী", name_en="KARIM", as_owner=True)
    make_person(u, name_bn="সালমা", name_en="SALMA", as_driver=True)
    c = api(u)
    assert [x["id"] for x in c.get(P + "persons/", {"q": "করিম"}).json()["results"]] == [str(a.pk)]
    assert c.get(P + "persons/", {"q": a.owner_profile.owner_no}).json()["count"] == 1
    assert c.get(P + "persons/", {"is_driver": "true"}).json()["count"] == 1
    assert c.get(P + "owners/").json()["count"] == 1 and c.get(P + "drivers/").json()["count"] == 1
    assert (
        c.get(P + "persons/", {"q": "9991234567"}).json()["count"] == 0
    )  # full NID never searched
    assert c.get(P + "drivers/").json()["results"][0]["training_status"] == "NONE"


def test_mobile_is_masked_without_view_mobile(staff):
    owner = staff(*ALL)
    p = make_person(owner)
    viewer = staff("page.owners")
    seen = api(viewer).get(f"{P}persons/{p.pk}/").json()
    assert seen["mobile"] == "017••••4521"
    assert api(owner).get(f"{P}persons/{p.pk}/").json()["mobile"] == "01712344521"


def test_permission_matrix(staff):
    admin = staff(*ALL)
    p = make_person(admin, nid="9991234567", as_driver=True)
    nobody, owners_only, drivers_only = staff(), staff("page.owners"), staff("page.drivers")
    creator, editor = staff("person.create"), staff("person.edit")
    verifier, revealer = staff("person.verify_nid"), staff("person.view_full_nid")
    pid = str(p.pk)
    cases = [
        ("get", "persons/", None, {nobody: 403, owners_only: 200, drivers_only: 200, creator: 403}),
        ("get", f"persons/{pid}/", None, {nobody: 403, owners_only: 200, editor: 403}),
        ("post", "persons/", body(), {owners_only: 403, editor: 403, creator: 201}),
        (
            "patch",
            f"persons/{pid}/",
            {"occupation": "x"},
            {owners_only: 403, creator: 403, editor: 200},
        ),
        (
            "post",
            "persons/lookup/",
            {"nid": "9991230001"},
            {nobody: 403, creator: 404, owners_only: 404},
        ),
        (
            "post",
            f"persons/{pid}/reveal-nid/",
            {"reason": "needs a long reason"},
            {owners_only: 403, editor: 403, revealer: 200},
        ),
        (
            "post",
            f"persons/{pid}/verify-nid/",
            None,
            {owners_only: 403, editor: 403, verifier: 422},
        ),
        (
            "post",
            f"persons/{pid}/profiles/",
            {"owner": True},
            {owners_only: 403, creator: 403, editor: 200},
        ),
        ("get", "owners/", None, {drivers_only: 403, owners_only: 200}),
        ("get", "drivers/", None, {owners_only: 403, drivers_only: 200}),
        ("patch", f"drivers/{pid}/", {"blood_group": "O+"}, {drivers_only: 403, editor: 200}),
        ("get", f"persons/{pid}/documents/", None, {nobody: 403, drivers_only: 200}),
        ("get", f"persons/{pid}/training/", None, {nobody: 403, owners_only: 200}),
        (
            "post",
            f"persons/{pid}/training/",
            {"provider": "A", "course": "B", "completed_on": "2026-01-01"},
            {owners_only: 403, editor: 201},
        ),
    ]
    for method, path, data, expect in cases:
        for user, code in expect.items():
            r = getattr(api(user), method)(P + path, data, format="json")
            assert r.status_code == code, (method, path, code, r.status_code, r.content[:200])
    assert APIClient().get(P + "persons/").status_code in (401, 403)


def test_reveal_returns_the_nid_once_with_an_audit_row_and_no_store(staff):
    admin = staff(*ALL)
    p = make_person(admin, nid="9991234567")
    c = api(admin)
    short = c.post(f"{P}persons/{p.pk}/reveal-nid/", {"reason": "short"}, format="json")
    assert short.status_code == 422 and short.json()["code"] == "REVEAL_REASON_REQUIRED"
    assert not AuditLog.objects.filter(action=AuditAction.VIEW_SENSITIVE).exists()
    ok = c.post(
        f"{P}persons/{p.pk}/reveal-nid/", {"reason": "Checking the NID copy"}, format="json"
    )
    assert ok.status_code == 200 and ok.json() == {"nid": "9991234567", "expires_in": 30}
    assert ok["Cache-Control"] == "no-store"
    assert AuditLog.objects.filter(action=AuditAction.VIEW_SENSITIVE, actor_user=admin).count() == 1
    denied = api(staff("page.owners")).post(
        f"{P}persons/{p.pk}/reveal-nid/", {"reason": "Checking the NID copy"}, format="json"
    )
    assert denied.status_code == 403 and "9991234567" not in denied.content.decode()


def test_update_nid_needs_a_reason_and_wards_are_validated(staff):
    u = staff(*ALL)
    p = make_person(u)
    c = api(u)
    r = c.patch(f"{P}persons/{p.pk}/", {"nid": "9997654321"}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "NID_CHANGE_REASON_REQUIRED"
    r = c.patch(
        f"{P}persons/{p.pk}/", {"nid": "9997654321", "reason": "Wrong digits typed"}, format="json"
    )
    assert r.status_code == 200 and r.json()["nid_masked"] == "•••••• 4321"
    bad = c.patch(
        f"{P}persons/{p.pk}/",
        {"present_ward": "00000000-0000-0000-0000-000000000000"},
        format="json",
    )
    assert bad.status_code == 400


def test_documents_verification_and_the_download_rule(staff):
    u = staff(*ALL)
    p = make_person(u)
    c = api(u)
    manual = c.post(f"{P}persons/{p.pk}/verify-nid/")
    assert manual.status_code == 422 and manual.json()["code"] == "NID_COPY_REQUIRED"
    f = pfile(u)
    d = c.post(
        f"{P}persons/{p.pk}/documents/",
        {"doc_type": "NID_COPY", "file_id": str(f.pk)},
        format="json",
    )
    assert d.status_code == 201 and d.json()["status"] == "PENDING"
    assert c.get(f"{P}persons/{p.pk}/documents/").json()[0]["original_name"] == "nid.pdf"
    v = c.post(
        f"{P}persons/{p.pk}/documents/{d.json()['id']}/verify/",
        {"status": "VERIFIED"},
        format="json",
    )
    assert v.status_code == 200 and v.json()["status"] == "VERIFIED"
    ok = c.post(f"{P}persons/{p.pk}/verify-nid/")
    assert ok.status_code == 200 and ok.json()["nid_verify_status"] == "MANUAL_VERIFIED"
    other = c.post(
        f"{P}persons/{make_person(u).pk}/documents/{d.json()['id']}/verify/",
        {"status": "VERIFIED"},
        format="json",
    )
    assert other.status_code == 404
    # a document uploaded by someone else is readable by staff holding page.owners
    from apps.core import files

    assert files.can_access(staff("page.owners"), f) and not files.can_access(
        staff("person.edit"), f
    )


def test_every_write_is_audited(staff):
    u = staff(*ALL)
    c = api(u)
    r = c.post(P + "persons/", body(as_owner=True), format="json")
    c.patch(f"{P}persons/{r.json()['id']}/", {"occupation": "Trader"}, format="json")
    entities = set(AuditLog.objects.values_list("entity", flat=True))
    assert {"person.person", "person.owner_profile"} <= entities
    assert services  # keeps the import used by the leak fixture's neighbours


def test_relinking_an_account_over_the_api_needs_the_permission_a_real_citizen_and_a_reason(
    staff, django_user_model
):
    """W2.1 follow-up: the officer endpoint refuses everyone it should."""
    officer = staff(*ALL)
    clerk = staff("page.owners")
    person = make_person(officer)
    other = make_person(officer)
    citizen = django_user_model.objects.create_user(
        "c-relink@x.test", "pw-12345-test", user_type="CITIZEN"
    )
    citizen.person = person
    citizen.save()
    url = P + f"persons/{other.pk}/relink-account/"
    ask = {"user_id": str(citizen.pk), "reason": "wrong NID typed"}
    assert api(clerk).post(url, ask, format="json").status_code == 403  # no person.verify_nid
    assert api(officer).post(url, {**ask, "reason": ""}, format="json").status_code == 400
    # a staff account is not a citizen account: not found
    not_citizen = {"user_id": str(officer.pk), "reason": "x"}
    assert api(officer).post(url, not_citizen, format="json").status_code == 404
    ok = api(officer).post(url, ask, format="json")
    assert ok.status_code == 200 and ok.json()["person_id"] == str(other.pk)
    citizen.refresh_from_db()
    assert citizen.person_id == other.pk
