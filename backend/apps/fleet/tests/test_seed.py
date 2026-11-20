import pytest
from django.core.management import call_command

from apps.fleet.models import ApprovedModel, Manufacturer
from apps.geo.models import ChargingPoint, Garage, ParkingArea

pytestmark = pytest.mark.django_db


def test_seed_is_idempotent_and_everything_is_marked_sample(capsys):
    call_command("seed_geo", verbosity=0)
    call_command("seed_fleet_masters")
    first = capsys.readouterr().out
    assert "2 manufacturers, 3 models, 7 places created" in first
    call_command("seed_fleet_masters")
    assert "0 manufacturers, 0 models, 0 places created" in capsys.readouterr().out
    assert Manufacturer.objects.filter(is_sample=True).count() == 2
    assert ApprovedModel.objects.filter(is_sample=True).count() == 3
    assert (
        Garage.objects.filter(is_sample=True).count(),
        ChargingPoint.objects.count(),
        ParkingArea.objects.count(),
    ) == (3, 2, 2)
    assert set(Garage.objects.values_list("garage_no", flat=True)) == {
        "GAR-000001",
        "GAR-000002",
        "GAR-000003",
    }
    assert all("Sample" in m.name_en for m in Manufacturer.objects.all())


def test_without_sample_wards_only_the_masters_are_created(capsys):
    call_command("seed_fleet_masters")
    assert "2 manufacturers, 3 models, 0 places created" in capsys.readouterr().out
