# ruff: noqa: F811
"""P3.4 API: registrations, downloads, public verify, citizen vehicles, search, profile."""

import pytest
from rest_framework.test import APIClient

from apps.compliance.models import AnnualCycle
from apps.core.models import AuditLog
from apps.fleet.models import QrToken, Registration
from apps.fleet.tests.factories import make_zone
from apps.workflow import issuance
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    person,
    world,
)
from apps.workflow.tests.test_issuance import (  # noqa: F401
    approved,
    object_store,
)

pytestmark = pytest.mark.django_db
R = "/api/v1/fleet/registrations/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks):
    app, cert = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    issuance.regenerate_documents(registration=reg)
    return {"app": app, "reg": reg, "cert": cert}


def test_the_registration_list_and_detail_are_scoped_to_the_zone(issued, person, django_user_model):
    reg = issued["reg"]
    nobody = django_user_model.objects.create_user(
        "n@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(nobody).get(R).status_code == 403  # no page.vehicles
    reader = person("approver")  # page.vehicles, but not the print/issue permissions
    got = api(reader).get(R).json()["results"]
    assert [r["registration_no"] for r in got] == [reg.registration_no]
    row = got[0]
    assert row["plate_no_bn"] == "ঢাকা দক্ষিণ-গ-০০০১" and row["eligible"] is True
    assert row["status_word"] == "VALID" and row["zone"]["code"] == "Z9"
    assert row["documents"] == {"plate": True, "plate_sheet": True, "blue_book": True}
    assert row["qr_svg"] == ""  # the QR image is for staff who may print the plate
    elsewhere = person("approver", zone=make_zone("Z1", "ক", "KA"))
    assert api(elsewhere).get(R).json()["results"] == []
    assert api(elsewhere).get(f"{R}{reg.pk}/").status_code == 404


def test_filters_by_zone_status_eligibility_and_plate_search(issued, person):
    reader = api(person("approver"))
    assert len(reader.get(R, {"zone": "Z9"}).json()["results"]) == 1
    assert reader.get(R, {"zone": "Z1"}).json()["results"] == []
    assert len(reader.get(R, {"eligible": "true"}).json()["results"]) == 1
    assert reader.get(R, {"eligible": "false"}).json()["results"] == []
    AnnualCycle.objects.filter(registration=issued["reg"]).update(status="OVERDUE")
    assert reader.get(R, {"eligible": "true"}).json()["results"] == []
    assert len(reader.get(R, {"eligible": "false"}).json()["results"]) == 1
    reg = issued["reg"]
    for term in ("গ-০০০১", "GA-0001", "ga 1", reg.registration_no, reg.vehicle.chassis_no):
        assert len(reader.get(R, {"search": term}).json()["results"]) == 1, term
    assert reader.get(R, {"search": "GA-0002"}).json()["results"] == []
    assert (
        len(
            reader.get(R, {"status": "ACTIVE", "application": str(issued["app"].pk)}).json()[
                "results"
            ]
        )
        == 1
    )


def test_downloads_need_their_permission_are_audited_and_show_the_qr_only_to_printers(
    issued, person
):
    reg = issued["reg"]
    reader = api(person("approver"))
    assert reader.get(f"{R}{reg.pk}/plate-pdf/").status_code == 403
    assert reader.get(f"{R}{reg.pk}/blue-book-pdf/").status_code == 403
    assert reader.post(f"{R}{reg.pk}/regenerate/").status_code == 403
    officer = api(person("officer"))
    detail = officer.get(f"{R}{reg.pk}/").json()
    assert detail["qr_svg"].startswith("data:image/svg+xml")
    token = QrToken.objects.get(registration=reg)
    assert detail["qr_url"] == f"https://verify.test/verify/{token.token}?s={token.signature}"
    assert reader.get(f"{R}{reg.pk}/").json()["qr_url"] == ""
    for path, kind in (
        ("plate-pdf", "plate"),
        ("plate-sheet-pdf", "plate_sheet"),
        ("blue-book-pdf", "blue_book"),
    ):
        link = officer.get(f"{R}{reg.pk}/{path}/")
        assert link.status_code == 200 and link.json()["url"].startswith("https://files.test/"), (
            path
        )
        log = AuditLog.objects.filter(action="EXPORT", entity="fleet.registration").latest("at")
        assert log.after["document"] == kind and log.after["registration_no"] == reg.registration_no
    again = officer.post(f"{R}{reg.pk}/regenerate/")
    assert again.status_code == 200 and again.json()["documents"]["blue_book"] is True
    bad = officer.post(f"{R}{reg.pk}/reissue-qr/", {}, format="json")
    assert bad.status_code == 400
    ok = officer.post(f"{R}{reg.pk}/reissue-qr/", {"reason": "plate stolen"}, format="json")
    assert ok.status_code == 200 and QrToken.objects.filter(registration=reg).count() == 2


def test_retry_issuance_issues_an_approved_application_and_is_idempotent(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    officer = api(person("officer"))
    assert not Registration.objects.exists()
    url = f"/api/v1/workflow/applications/{app.pk}/retry-issuance/"
    out = officer.post(url)
    assert (
        out.status_code == 200 and out.json()["state"] == "ISSUED" and out.json()["registration_id"]
    )
    assert officer.post(url).status_code == 200 and Registration.objects.count() == 1
    assert (
        api(person("approver")).post(url).status_code == 403
    )  # needs registration.issue_documents


def test_public_verify_answers_valid_for_a_good_signature_and_unknown_for_anything_else(issued):
    reg = issued["reg"]
    token = QrToken.objects.get(registration=reg)
    client = api()
    url = f"/api/v1/public/verify/{token.token}/"
    ok = client.get(url, {"s": token.signature}).json()
    assert ok["status"] == "VALID" and ok["signature_valid"] is True
    assert ok["plate_no_en"] == reg.plate_no_en and ok["zone"]["code"] == "Z9"
    assert set(ok) == {
        "status", "signature_valid", "plate_no_bn", "plate_no_en", "zone", "valid_until",
        "owner_initials", "checked_at",
    }  # fmt: skip
    assert "nid" not in str(ok).lower() and ok["owner_initials"].endswith(".")
    tampered = (
        token.signature[:-2] + ("A" if token.signature[-2] != "A" else "B") + token.signature[-1]
    )
    assert client.get(url, {"s": tampered}).json() == {
        "status": "UNKNOWN",
        "signature_valid": False,
    }
    assert client.get(url).json() == {"status": "UNKNOWN", "signature_valid": False}
    assert client.get("/api/v1/public/verify/nosuchtoken123/", {"s": token.signature}).json() == {
        "status": "UNKNOWN",
        "signature_valid": False,
    }


def test_public_verify_reports_the_registration_state(issued):
    reg = issued["reg"]
    token = QrToken.objects.get(registration=reg)
    url = f"/api/v1/public/verify/{token.token}/"
    q = {"s": token.signature}
    client = api()
    Registration.objects.filter(pk=reg.pk).update(status="SUSPENDED")
    assert client.get(url, q).json()["status"] == "SUSPENDED"
    Registration.objects.filter(pk=reg.pk).update(status="CANCELLED")
    assert client.get(url, q).json()["status"] == "CANCELLED"
    Registration.objects.filter(pk=reg.pk).update(status="ACTIVE")
    AnnualCycle.objects.filter(registration=reg).update(status="OVERDUE")
    assert client.get(url, q).json()["status"] == "NOT_ELIGIBLE"
    AnnualCycle.objects.filter(registration=reg).update(status="COMPLIANT")
    QrToken.objects.filter(pk=token.pk).update(revoked_at=reg.created_at)
    assert client.get(url, q).json()["status"] == "REVOKED"


def test_the_public_key_endpoint_and_a_reissued_qr(issued, world):
    from apps.fleet import qr

    key = api().get("/api/v1/public/qr-public-key/").json()
    assert key["algorithm"] == "Ed25519" and key["public_key"] == qr.public_key_b64()
    reg = issued["reg"]
    old = QrToken.objects.get(registration=reg)
    new = issuance.reissue_qr(registration=reg, reason="copied", actor=world.actor)
    assert (
        api().get(f"/api/v1/public/verify/{old.token}/", {"s": old.signature}).json()["status"]
        == "REVOKED"
    )
    assert (
        api().get(f"/api/v1/public/verify/{new.token}/", {"s": new.signature}).json()["status"]
        == "VALID"
    )


def test_verify_is_throttled_per_ip(issued, settings):
    from django.core.cache import cache

    cache.clear()
    client = api()
    codes = [client.get("/api/v1/public/verify/x/").status_code for _ in range(62)]
    assert codes[:60] == [200] * 60 and codes[60] == 429
    cache.clear()


def test_the_vehicle_profile_and_search_know_the_registration(issued, person):
    reg = issued["reg"]
    officer = api(person("officer"))
    profile = officer.get(f"/api/v1/fleet/vehicles/{reg.vehicle_id}/profile/").json()
    assert profile["registration"]["registration_no"] == reg.registration_no
    assert profile["eligibility"]["status"] == "VALID" and profile["fitness"]["status"] == "VALID"
    for term in ("গ-০০০১", "GA-0001"):
        found = officer.get("/api/v1/search/", {"q": term}).json()["vehicles"]
        assert [v["plate_no_en"] for v in found] == [reg.plate_no_en], term


def test_the_owner_sees_the_plate_status_and_downloads_only_their_own_documents(
    issued, django_user_model
):
    from apps.fleet import selectors as fleet_selectors

    reg = issued["reg"]
    owner = fleet_selectors.current_owner(reg.vehicle).person
    me = django_user_model.objects.create_user(
        "owner@example.com", None, user_type="CITIZEN", person=owner
    )
    other = django_user_model.objects.create_user("other@example.com", None, user_type="CITIZEN")
    mine = api(me).get("/api/v1/citizen/vehicles/").json()
    assert len(mine) == 1
    card = mine[0]["registration"]
    assert card["plate_no_bn"] == reg.plate_no_bn and card["status_word"] == "VALID"
    assert (
        card["qr_svg"].startswith("data:image/svg+xml")
        and card["has_blue_book"]
        and card["has_plate"]
    )
    base = f"/api/v1/citizen/vehicles/{reg.vehicle_id}"
    for kind in ("blue-book", "plate"):
        got = api(me).get(f"{base}/{kind}/")
        assert got.status_code == 200 and got.json()["url"].startswith("https://files.test/"), kind
    assert AuditLog.objects.filter(action="EXPORT", entity="fleet.registration").exists()
    assert api(me).get(f"{base}/other/").status_code == 404
    assert api(other).get(f"{base}/blue-book/").status_code == 404  # someone else's vehicle
    assert api(other).get("/api/v1/citizen/vehicles/").json() == []
    assert api().get(f"{base}/blue-book/").status_code in (401, 403)
