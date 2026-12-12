"""R2.2: login-only QR links: resolver, police role, retired public pages, logging."""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.fleet import qr_services
from apps.fleet.models import QrToken
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.ops.models import QrResolution
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
R = "/api/v1/qr/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def _clear_throttle():
    cache.clear()
    yield
    cache.clear()


def test_anonymous_visitors_get_nothing_and_no_log_row(issued):  # noqa: F811
    token = QrToken.objects.get(registration=issued["reg"])
    out = api().get(f"{R}{token.token}/resolve/")
    assert out.status_code in (401, 403) and token.token not in out.content.decode()
    assert not QrResolution.objects.exists()


def test_staff_with_the_permission_land_on_the_vehicle_profile(issued, person):  # noqa: F811
    reg = issued["reg"]
    token = QrToken.objects.get(registration=reg)
    officer = person("officer")
    out = api(officer).get(f"{R}{token.token}/resolve/")
    assert out.status_code == 200
    assert out.json() == {
        "result": "OK",
        "target_type": "VEHICLE",
        "target_id": str(reg.vehicle_id),
        "path": f"/vehicles/{reg.vehicle_id}",
    }
    body = out.content.decode()
    assert reg.plate_no_en not in body and reg.registration_no not in body  # ids only
    row = QrResolution.objects.get()
    assert row.user == officer and row.token == token.token and row.result == "OK"
    assert row.target_type == "VEHICLE"


def test_the_card_qr_opens_the_owner_profile(issued, person):  # noqa: F811
    reg = issued["reg"]
    owner = reg.owner_person
    card = qr_services.owner_token(actor=person("officer"), person_id=owner.pk)
    assert qr_services.owner_token(actor=person("officer"), person_id=owner.pk).pk == card.pk
    out = api(person("officer")).get(f"{R}{card.token}/resolve/").json()
    assert out["target_type"] == "OWNER" and out["path"] == f"/owners/{owner.pk}"


def test_a_citizen_gets_no_data_only_the_neutral_answer(issued, django_user_model):  # noqa: F811
    token = QrToken.objects.get(registration=issued["reg"])
    citizen = django_user_model.objects.create_user("c@x.com", "pw-12345-test", user_type="CITIZEN")
    out = api(citizen).get(f"{R}{token.token}/resolve/")
    assert out.status_code == 200 and out.json() == {"result": "CITIZEN"}
    assert QrResolution.objects.get().result == "CITIZEN"


def test_staff_without_the_permission_are_refused(issued, django_user_model):  # noqa: F811
    token = QrToken.objects.get(registration=issued["reg"])
    nobody = django_user_model.objects.create_user("n@x.com", "pw-12345-test", user_type="STAFF")
    out = api(nobody).get(f"{R}{token.token}/resolve/")
    assert out.status_code == 403 and out.json() == {"result": "NOT_ALLOWED"}


def test_unknown_and_revoked_tokens_look_the_same_to_everyone(issued, person):  # noqa: F811
    token = QrToken.objects.get(registration=issued["reg"])
    officer = api(person("officer"))
    unknown = officer.get(f"{R}{'x' * 22}/resolve/")
    QrToken.objects.filter(pk=token.pk).update(revoked_at=token.issued_at)
    revoked = officer.get(f"{R}{token.token}/resolve/")
    assert unknown.status_code == revoked.status_code == 404
    assert unknown.json() == revoked.json() == {"result": "NOT_FOUND"}
    assert set(QrResolution.objects.values_list("result", flat=True)) == {"NOT_FOUND"}


def test_probing_is_rate_limited_per_user(issued, person):  # noqa: F811
    officer = api(person("officer"))
    codes = [officer.get(f"{R}{'y' * 22}/resolve/").status_code for _ in range(62)]
    assert codes[:60] == [404] * 60 and codes[60] == 429


def test_police_see_every_zone_with_the_full_nid_and_cannot_edit(issued, person):  # noqa: F811
    from apps.iam.registry import DEFAULT_ROLES

    role = next(r for r in DEFAULT_ROLES if r.code == "police_viewer")
    assert role.permissions == {
        "page.dashboard",  # the common base: home, own profile, photo upload
        "file.upload",
        "staff.edit_own_profile",
        "document.view",
        "page.owners",
        "page.vehicles",
        "profile.view_via_qr",
        "chassis.view",  # R3.1: the chassis master is readable, never writable
        "page.watch",  # X13.4: the watch list is a read-only page (acting needs watch.manage)
    }  # exactly: view only, no write permission of any name (X2.1: no field permissions)
    other_zone = make_zone("Z8", "খ", "KHA")
    police = person("police_viewer", scope=ScopeType.ALL)
    elsewhere = person("officer", zone=other_zone)
    token = QrToken.objects.get(registration=issued["reg"])
    assert api(police).get(f"{R}{token.token}/resolve/").status_code == 200
    reg = issued["reg"]
    url = f"/api/v1/fleet/vehicles/{reg.vehicle_id}/profile/"
    assert api(police).get(url).status_code == 200  # any zone
    assert api(elsewhere).get(url).status_code in (403, 404)  # an officer of another zone cannot
    pid = reg.owner_person_id
    shown = api(police).get(f"/api/v1/person/persons/{pid}/")
    assert shown.status_code == 200 and shown.json()["nid"]  # in full, no reveal step (ADR-X01)
    assert (
        api(police)
        .patch(f"/api/v1/person/persons/{pid}/", {"mobile": "01700000000"}, format="json")
        .status_code
        == 403
    )
    assert (
        api(police).post("/api/v1/workflow/drafts/", {"type": "NEW"}, format="json").status_code
        == 403
    )


def test_which_roles_may_scan_to_a_profile():
    from apps.iam.registry import DEFAULT_ROLES

    holders = {r.code for r in DEFAULT_ROLES if "profile.view_via_qr" in r.permissions}
    assert {"police_viewer", "dscc_admin", "super_admin"} <= holders
    assert all(
        # audit X3: a licence profile is a profile too (its QR resolves like a plate's)
        {"page.owners", "page.vehicles", "page.licences"} & r.permissions or r.code == "super_admin"
        for r in DEFAULT_ROLES
        if r.code in holders
    )  # only roles that open profiles at all


def test_a_cancelled_registration_qr_stops_resolving(issued, person):  # noqa: F811
    from apps.fleet.models import Registration

    reg = issued["reg"]
    token = QrToken.objects.get(registration=reg)
    QrToken.objects.filter(pk=token.pk).update(revoked_at=token.issued_at)
    Registration.objects.filter(pk=reg.pk).update(status="CANCELLED")
    assert api(person("officer")).get(f"{R}{token.token}/resolve/").status_code == 404
