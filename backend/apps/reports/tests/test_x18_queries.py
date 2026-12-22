"""X18-T8: a list costs the same number of queries for 2 rows and for 6 (no query per row), the
settings list needs a handful, the city is read once, and the applications list has no DISTINCT."""

from datetime import date

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from apps.core import city, settings_store
from apps.person.models import OwnerProfile, Person

from .conftest import make_registration

pytestmark = pytest.mark.django_db


def _owner(n):
    owner = Person.objects.create(
        name_bn=f"মালিক {n}", name_en=f"Owner {n}", date_of_birth=date(1985, 1, 1),
        gender="MALE", nid_hash=f"qh-{n}", nid_last4="4417",
    )  # fmt: skip
    OwnerProfile.objects.create(person=owner, owner_no=f"OWN-Q-{n}")
    return owner


@pytest.fixture
def api(django_user_model, grant):
    user = django_user_model.objects.create_user(
        "q18@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "page.vehicles", "page.applications", "registration.print_plate")
    client = APIClient()
    client.force_authenticate(user)
    return client


def _queries(client, url):
    client.get(url)  # warm: caches, plans
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(url)
    assert response.status_code == 200
    return len(ctx), response


def test_the_registrations_list_has_no_query_per_row(api):
    from apps.fleet.tests.factories import make_zone

    zone = make_zone("Q1")
    for n in range(2):
        make_registration(_owner(n), zone)
    few, _ = _queries(api, "/api/v1/fleet/registrations/")
    for n in range(2, 6):
        make_registration(_owner(n), zone)
    many, response = _queries(api, "/api/v1/fleet/registrations/")
    assert response.json()["count"] == 6
    assert many == few


def test_the_vehicles_list_has_no_query_per_row(api):
    from apps.fleet.tests.factories import make_zone

    zone = make_zone("Q2")
    for n in range(2):
        make_registration(_owner(n), zone)
    few, _ = _queries(api, "/api/v1/fleet/vehicles/")
    for n in range(2, 6):
        make_registration(_owner(n), zone)
    many, response = _queries(api, "/api/v1/fleet/vehicles/")
    assert response.json()["count"] == 6
    assert many == few
    assert response.json()["results"][0]["owner_name_en"].startswith("Owner")


def test_the_settings_list_does_not_ask_twice_per_setting(django_user_model, grant):
    from apps.core.settings_registry import REGISTRY

    user = django_user_model.objects.create_user(
        "q18-root@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, *{d.permission for d in REGISTRY.values()})
    client = APIClient()
    client.force_authenticate(user)
    count, response = _queries(client, "/api/v1/core/settings/")
    assert len(response.json()["settings"]) > 100
    assert count < 40  # it was two per setting: 374


def test_the_city_is_read_once_and_follows_a_saved_setting(db):
    city.get_city()
    with CaptureQueriesContext(connection) as ctx:
        again = city.get_city()
    assert len(ctx) == 0
    settings_store.save_current("CITY_CODE", "XYZ", group="city")
    assert city.get_city().code == "XYZ" != again.code


def test_the_applications_list_does_not_use_distinct(api):
    with CaptureQueriesContext(connection) as ctx:
        api.get("/api/v1/workflow/applications/")
    assert not [q for q in ctx.captured_queries if "SELECT DISTINCT" in q["sql"]]
