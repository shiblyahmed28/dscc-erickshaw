# ruff: noqa: F811
"""X11 final review, block F2: a write on an inspection or a certificate reaches what its own
right reaches, not everything the officer may read."""

import pytest

from apps.compliance.models import Inspection
from apps.compliance.tests.test_fitness import (  # noqa: F401
    api,
    case,
    fees_on,
    object_store,
    run,
    seeded,
)
from apps.fleet.tests.factories import make_zone
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Permission, Role, RolePermission, UserRole
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db
URL = "/api/v1/compliance/"


def give(user, code, permissions, zone=None):
    """``user`` holds ``permissions`` everywhere, or in ``zone`` only."""
    role = Role.objects.create(code=code, name_bn=code, name_en=code)
    for p in permissions:
        RolePermission.objects.create(role=role, permission=Permission.objects.get(code=p))
    UserRole.objects.create(
        user=user,
        role=role,
        scope_type=ScopeType.OP_ZONE if zone else ScopeType.ALL,
        scope_ids=[zone.pk] if zone else [],
    )
    access.bump_user_version(user.pk)


@pytest.fixture
def wide_reader(django_user_model):
    """Reads fitness everywhere; records and countersigns in another zone only."""
    user = django_user_model.objects.create_user(
        "wide@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    give(user, "reads_all", ["page.fitness"])
    give(
        user,
        "acts_elsewhere",
        ["inspection.record", "fitness.countersign"],
        make_zone("OT", "ঠ", "TH"),
    )
    return user


def test_a_wide_reader_cannot_record_outside_the_recording_area(case, wide_reader):
    c = api(wide_reader)
    body = {"vehicle": str(case["vehicle"].pk), "kind": "INITIAL"}
    before = Inspection.objects.count()
    assert c.post(f"{URL}inspections/", body, format="json").status_code == 404
    assert Inspection.objects.count() == before
    insp = run(case)
    assert c.get(f"{URL}inspections/{insp.pk}/").status_code == 200  # reading stays wide
    for method, path in (
        ("put", "results"),
        ("put", "verification"),
        ("post", "complete"),
        ("post", "reinspect"),
        ("post", "chip-check"),
    ):
        r = getattr(c, method)(f"{URL}inspections/{insp.pk}/{path}/", {"url": "x"}, format="json")
        assert r.status_code == 404, (path, r.status_code, r.content)


def test_a_wide_reader_cannot_countersign_outside_the_countersign_area(case, wide_reader):
    cert = run(case).certificate
    c = api(wide_reader)
    assert c.get(f"{URL}certificates/{cert.pk}/").status_code == 200
    for path in ("countersign", "refuse", "revoke"):
        r = c.post(f"{URL}certificates/{cert.pk}/{path}/", {"reason": "x"}, format="json")
        assert r.status_code == 404, (path, r.status_code, r.content)
