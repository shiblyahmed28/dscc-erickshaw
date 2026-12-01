"""X2.1: the NID leak guard of this package (``conftest.py``) spots realistic NIDs, not only the
999… ones, and a person's audit trail never holds the plain number (it is sealed)."""

import json

import pytest

from apps.core.models import AuditLog
from apps.person.tests.conftest import leaks, stored_nids
from apps.person.tests.factories import make_person

pytestmark = pytest.mark.django_db

REALISTIC = "1987654321098"  # 13 digits, no 999 prefix (ADR-X02)


@pytest.fixture
def actor(admin_user):
    return admin_user


def test_the_guard_knows_stored_realistic_nids_and_spots_them(actor):
    make_person(actor, nid=REALISTIC)
    nids = stored_nids()
    assert REALISTIC in nids
    assert leaks(f"lookup failed for {REALISTIC}", nids) == [REALISTIC]
    assert leaks(f"id 4{REALISTIC}7", nids) == []  # part of a longer number is not a NID
    assert leaks("lookup failed for 9991234567", set()) == ["9991234567"]


def test_a_realistic_nid_stays_sealed_in_the_audit_trail(actor):
    make_person(actor, nid=REALISTIC)
    text = json.dumps([[r.before, r.after] for r in AuditLog.objects.all()], ensure_ascii=False)
    assert REALISTIC not in text and "nid_sealed" in text
