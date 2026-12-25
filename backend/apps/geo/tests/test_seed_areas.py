"""The official list of areas (mahallas): complete, loaded once, and never over an edit."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.geo import area_services as svc
from apps.geo import sample
from apps.geo.models import Area, Ward

pytestmark = pytest.mark.django_db


def test_the_official_list_fills_every_ward_in_both_languages(seeded, capsys):
    call_command("seed_areas")
    assert "areas created" in capsys.readouterr().out
    rows = svc.read_rows("a.csv", sample.AREAS_OFFICIAL.read_bytes())
    assert Area.objects.count() == len(rows)
    assert set(Area.objects.values_list("ward__number", flat=True)) == set(range(1, 76))
    assert not Area.objects.filter(name_bn="").exists()
    assert not Area.objects.filter(name_en="").exists()
    assert any(a.ward.number == 26 for a in svc.search_areas(q="Azimpur"))
    assert any(a.ward.number == 26 for a in svc.search_areas(q="আজিমপুর"))


def test_seeding_again_keeps_what_an_administrator_changed(seeded, capsys):
    call_command("seed_areas")
    total = Area.objects.count()
    renamed = Area.objects.get(ward__number=2)
    renamed.name_en, renamed.name_bn = "Goran New", "গোড়ান নতুন"
    renamed.save()
    Area.objects.filter(ward__number=3).update(is_active=False)
    call_command("seed_areas")
    assert "loaded before" in capsys.readouterr().out
    renamed.refresh_from_db()
    assert renamed.name_en == "Goran New"
    assert Area.objects.count() == total
    assert not Area.objects.get(ward__number=3).is_active


def test_an_area_the_ward_already_has_is_left_as_it_is(seeded):
    ward = Ward.objects.get(number=2)
    mine = Area.objects.create(ward=ward, name_en="Goran Area", name_bn="গোড়ান", is_active=False)
    call_command("seed_areas")
    mine.refresh_from_db()
    assert (mine.name_en, mine.is_active) == ("Goran Area", False)
    assert Area.objects.filter(ward=ward).count() == 1


def test_an_address_form_gets_the_whole_list(
    django_user_model, seeded, django_assert_max_num_queries
):
    call_command("seed_areas")
    client = APIClient()
    client.force_authenticate(
        django_user_model.objects.create_user("c@x.local", "pw-12345-test", user_type="CITIZEN")
    )
    with django_assert_max_num_queries(10) as seen:
        rows = client.get("/api/v1/geo/lookup/areas/").json()
    assert not any('"boundary"' in q["sql"] for q in seen.captured_queries)
    assert len(rows) == Area.objects.count() > 700
    assert {r["ward_number"] for r in rows} == set(range(1, 76))
    assert 20 < len(client.get("/api/v1/geo/lookup/areas/", {"q": "lane"}).json()) <= 100
