"""X10.3 audit (X2.6): one thing counts once per NID, and the hub is told when a licence ends."""

from datetime import date, timedelta
from unittest import mock

import pytest

from apps.fleet.tests.factories import make_garage, make_ward, make_zone
from apps.licensing import jobs
from apps.licensing import services as licensing_services
from apps.licensing.models import Licence
from apps.person import nid_limits
from apps.person.tests.test_x26_nid_limits import licence as driver_card
from apps.person.tests.test_x26_nid_limits import person_with_nid

pytestmark = pytest.mark.django_db


def count(person, kind):
    return nid_limits.local_counts(person)[kind]


def test_an_old_driver_card_and_the_licence_it_became_count_once():
    person = person_with_nid()
    card = driver_card(person)
    mapped = licensing_services.issue(actor=None, kind="DRIVING", holder_person=person)
    Licence.objects.filter(pk=mapped.pk).update(legacy_reference=f"DRIVER_CARD:{card.pk}")
    assert count(person, "DRIVING") == 1


def test_a_driver_card_and_another_driving_licence_still_count_two():
    person = person_with_nid()
    driver_card(person)
    licensing_services.issue(actor=None, kind="DRIVING", holder_person=person)
    assert count(person, "DRIVING") == 2


def test_a_licensed_garage_counts_once():
    person = person_with_nid()
    make_garage(make_ward(71, make_zone("Z91", "ক৯", "K9")), owner=person)  # factory licenses it
    assert Licence.objects.filter(holder_person=person, kind="GARAGE").count() == 1
    assert count(person, "GARAGE") == 1


@pytest.mark.parametrize("how", ["suspend", "cancel", "expire", "renew"])
def test_the_hub_is_told_when_a_licence_changes(how):
    person = person_with_nid()
    row = licensing_services.issue(actor=None, kind="DRIVING", holder_person=person)
    with mock.patch.object(nid_limits, "report_later") as told:
        if how == "suspend":
            licensing_services.suspend(actor=None, licence=row, reason="x")
        elif how == "cancel":
            licensing_services.cancel(actor=None, licence=row, reason="x")
        elif how == "expire":
            past = date.today() - timedelta(days=1)
            Licence.objects.filter(pk=row.pk).update(
                valid_from=past - timedelta(days=10), valid_until=past
            )
            assert jobs._expire_one(row.pk, date.today())
        else:
            licensing_services.renew(actor=None, licence=row)
    told.assert_called_once_with(person.pk)
