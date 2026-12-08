"""X10.3 audit (rule 2): a NID typed into any list's search box is refused before a view runs, so it
never reaches a query, a log line written by the app, or a response. Before the guard only the
global search, the invoice search and the citizen accounts refused it; the owner, driver, vehicle,
licence and act-as lists searched with it."""

import pytest
from rest_framework.test import APIClient

from apps.person.tests.factories import fake_nid

pytestmark = pytest.mark.django_db

LISTS = (
    "/api/v1/person/persons/",
    "/api/v1/person/owners/",
    "/api/v1/person/drivers/",
    "/api/v1/fleet/vehicles/",
    "/api/v1/licensing/licences/",
    "/api/v1/iam/act-as/citizens/",
)


@pytest.mark.parametrize("path", LISTS)
@pytest.mark.parametrize("digits", [10, 13, 17])
def test_a_nid_in_a_list_search_is_refused_without_echoing_it(path, digits):
    nid = fake_nid(digits) if digits != 10 else "1234567890"
    for name in ("q", "search"):
        res = APIClient().get(path, {name: nid})
        assert res.status_code == 422, (path, name)
        assert res.json()["code"] == "SEARCH_NID_USE_POST"
        assert nid not in res.content.decode()


def test_spaces_dashes_and_bangla_digits_do_not_hide_a_nid():
    for typed in ("123 456 7890", "123-456-7890", "১২৩৪৫৬৭৮৯০"):
        res = APIClient().get(LISTS[0], {"q": typed})
        assert res.status_code == 422, typed


def test_a_parameter_named_nid_is_refused_whatever_it_holds():
    res = APIClient().get(LISTS[0], {"nid": "x"})
    assert res.status_code == 422


@pytest.mark.parametrize("term", ["করিম", "01712345678", "+8801712345678", "1234", "DSCC-ER-2026"])
def test_other_search_text_reaches_the_view(term):
    res = APIClient().get(LISTS[0], {"q": term})
    assert res.status_code in (401, 403)  # the view ran: it asks for a login


def test_a_post_body_is_not_touched():
    res = APIClient().post("/api/v1/search/", {"q": "1234567890"}, format="json")
    assert res.status_code in (401, 403)
