"""X9.2: ``seed_starter`` builds a usable demo, twice in a row without doubling it, with invented
but realistic data (no 999 NIDs), and refuses to run outside a development build."""

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.management.commands.seed_starter import PEOPLE, STOPS, starter_mobile, starter_nid
from apps.fleet.models import ChassisMaster, Manufacturer, Vehicle
from apps.licensing.models import Committee, Licence
from apps.person.models import Person
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db


def test_the_invented_nids_and_mobiles_are_realistic_and_unique():
    nids = [starter_nid(i) for i in range(400)]
    assert len(set(nids)) == len(nids)
    assert {len(n) for n in nids} == {10, 13, 17}
    assert all(n.isdigit() and not n.startswith("999") and not n.endswith("0000") for n in nids)
    mobiles = [starter_mobile(i) for i in range(400)]
    assert len(set(mobiles)) == len(mobiles)
    assert all(m.startswith("01") and len(m) == 11 and m.isdigit() for m in mobiles)
    assert len(PEOPLE) >= 20 and len(STOPS) == 20


def test_it_refuses_to_run_outside_a_development_build(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_starter")
    settings.DEBUG = True
    settings.PAYMENT_MODE = "live"
    with pytest.raises(CommandError):
        call_command("seed_starter")


def test_it_builds_a_usable_demo_and_a_second_run_adds_nothing(
    settings, tmp_path, admin_user, capsys
):
    settings.DEBUG = True
    settings.PAYMENT_MODE = "mock"
    settings.BASE_DIR = tmp_path  # the sale codes file goes here, not into the repository
    call_command("seed_all", verbosity=0)
    call_command("seed_starter")
    first = {
        "vehicles": Application.objects.filter(type="NEW").count(),
        "makers": Manufacturer.objects.filter(code__in=["STAR1", "STAR2"]).count(),
        "chassis": ChassisMaster.objects.count(),
        "licences": Licence.objects.count(),
        "people": Person.objects.count(),
        "committees": Committee.objects.count(),
    }
    assert first["vehicles"] == 20
    states = set(Application.objects.filter(type="NEW").values_list("state", flat=True))
    assert len(states) >= 5  # different states, not twenty copies of one
    assert first["makers"] == 2
    assert Licence.objects.filter(kind="LEARNER").count() == 1
    assert Licence.objects.filter(kind="DRIVING").count() == 9
    assert (tmp_path / "starter_sale_codes.local.txt").read_text().strip()
    from apps.enforcement.models import EnfCase
    from apps.finance.models import Invoice

    assert EnfCase.objects.count() == 4
    fines = Invoice.objects.filter(kind="FINE")
    assert fines.filter(status="PAID").exists() and fines.exclude(status="PAID").exists()
    call_command("seed_starter")
    assert Application.objects.filter(type="NEW").count() == first["vehicles"]
    assert ChassisMaster.objects.count() == first["chassis"]
    assert Licence.objects.count() == first["licences"]
    assert Person.objects.count() == first["people"]
    assert Committee.objects.count() == first["committees"]
    assert Vehicle.objects.count() >= 1
    assert EnfCase.objects.count() == 4
