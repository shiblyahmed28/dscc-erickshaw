# ruff: noqa: F811
"""M2.2: the officer's day, search, own cases and tasks: numbers, kinds, scope and paging."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core import pii
from apps.enforcement.models import EnfCase
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.licensing.models import Licence
from apps.mobile import search as mobile_search
from apps.ops.models import QrResolution
from apps.workflow import simulation
from apps.workflow.approval_selectors import visible_tasks
from apps.workflow.tests.test_engine import submitted

from .test_cases import (  # noqa: F401
    M,
    _seeds,
    api,
    approved,
    form,
    inspector,
    issued,
    masters,
    object_store,
    person,
    send,
    world,
)

pytestmark = pytest.mark.django_db


def bangla(text):
    return text.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


@pytest.fixture
def make_other_zone(db):
    return make_zone("Z8", "খ", "KHA")


@pytest.fixture
def submitted_application(world):
    """Submitted, paid and booked: it waits for the police inspector."""
    return simulation.advance(submitted(world), world.actor)


def find(user, text):
    return api(user).post(f"{M}search/", {"q": text}, format="json")


def ids(out, kind):
    assert out.status_code == 200, out.content
    return [r["id"] for r in out.json()["results"] if r["type"] == kind]


def test_the_day_counts_only_this_officer_and_today(issued, inspector, person):
    reg, colleague = issued["reg"], person("police_inspector", scope=ScopeType.ALL)
    send(inspector, form("vehicle", reg.vehicle_id))
    send(colleague, form("vehicle", reg.vehicle_id), key="key-2")
    old = send(inspector, form("vehicle", reg.vehicle_id, place="কাল"), key="key-3").json()
    EnfCase.objects.filter(pk=old["case_id"]).update(filed_at=timezone.now() - timedelta(days=1))
    for user, result in ((inspector, "OK"), (inspector, "NOT_FOUND"), (colleague, "OK")):
        QrResolution.objects.create(user=user, token="t" * 10, result=result)

    body = api(inspector).get(f"{M}dashboard/").json()

    today = EnfCase.objects.filter(filed_by=inspector).exclude(pk=old["case_id"]).get()
    assert (body["scans_today"], body["cases_today"]) == (1, 1)
    assert today.fine_invoice is not None
    assert body["fines_today"] == f"{today.fine_invoice.total:.2f}"
    assert [c["id"] for c in body["recent_cases"]] == [str(today.pk), old["case_id"]]


@pytest.mark.parametrize(
    ("typed", "kind"),
    [
        ("1234567890", "nid"),
        ("১২৩৪৫৬৭৮৯০১২৩", "nid"),
        ("12345678901234567", "nid"),
        ("01711000000", "mobile"),
        (bangla("01711-000000"), "mobile"),
        ("DSCC-DL-2026-00045", "licence"),
        ("dscc-dl-২০২৬-০০০৪৫", "licence"),
        ("DSCC-ER-2026-000064", "registration"),
        ("খ ০১ ০০০৬৪", "registration"),
        ("করিম", "text"),
        ("123", "text"),
    ],
)
def test_what_was_typed_is_recognised(typed, kind):
    assert mobile_search.kind_of(typed) == kind


def test_search_finds_each_kind_with_bangla_digits_too(issued, inspector, person):
    reg, officer = issued["reg"], person("officer")
    holder = reg.owner_person
    licence = Licence.objects.create(
        kind="DRIVING",
        licence_no="DSCC-DL-2026-90045",
        holder_person=holder,
        valid_from=timezone.localdate(),
        valid_until=timezone.localdate() + timedelta(days=365),
    )
    vehicle, owner = str(reg.vehicle_id), str(holder.pk)

    for text in (reg.plate_no_en, reg.plate_no_bn, reg.registration_no):
        for typed in (text, bangla(text)):
            assert vehicle in ids(find(officer, typed), "vehicle"), typed
            assert vehicle in ids(find(inspector, typed), "vehicle"), typed
    nid = pii.plain_nid(holder)
    for typed in (nid, bangla(nid)):
        assert owner in ids(find(officer, typed), "person")
        assert owner in ids(find(inspector, typed), "person")
    for typed in (holder.mobile, bangla(holder.mobile)):
        assert owner in ids(find(officer, typed), "person")
    for typed in (licence.licence_no, bangla(licence.licence_no)):
        assert str(licence.pk) in ids(find(inspector, typed), "licence")


def test_search_is_a_post_with_a_right_and_a_rate(issued, inspector, person):
    assert api(inspector).get(f"{M}search/?q=karim").status_code == 403
    # an NID in an address is refused before it reaches any page
    assert api(inspector).get(f"{M}search/?q=1234567890").json()["code"] == "SEARCH_NID_USE_POST"
    assert find(inspector, "ab").json()["code"] == "SEARCH_TOO_SHORT"
    codes = {find(inspector, "nothing-here").status_code for _ in range(61)}
    assert codes == {200, 429}


def test_my_cases_are_paged_and_filtered(issued, inspector, person):
    reg, colleague = issued["reg"], person("police_inspector", scope=ScopeType.ALL)
    mine = [
        send(inspector, form("vehicle", reg.vehicle_id, place=f"স্থান {n}"), key=f"k{n}").json()
        for n in range(3)
    ]
    send(colleague, form("vehicle", reg.vehicle_id), key="other")
    now = timezone.now()
    for n, days in enumerate((0, 5, 20)):
        EnfCase.objects.filter(pk=mine[n]["case_id"]).update(filed_at=now - timedelta(days=days))

    def listed(**query):
        return api(inspector).get(f"{M}cases/", {"mine": "1", **query}).json()

    first = listed(page_size=2)
    assert [r["id"] for r in first["results"]] == [mine[0]["case_id"], mine[1]["case_id"]]
    assert first["next"]
    second = listed(page_size=2, page=2)
    assert [r["id"] for r in second["results"]] == [mine[2]["case_id"]] and not second["next"]
    assert [listed(period=p)["count"] for p in ("today", "7d", "30d")] == [1, 2, 3]


def test_a_case_shows_its_payment_and_photos(issued, inspector):
    reg = issued["reg"]
    pk = send(inspector, form("vehicle", reg.vehicle_id, photos=2)).json()["case_id"]

    body = api(inspector).get(f"{M}cases/{pk}/").json()

    assert body["payment"]["code"] == "UNPAID" and body["due_date"]
    assert body["subject_en"] == reg.plate_no_en
    assert body["payer_bn"] == reg.owner_person.name_bn
    assert len(body["photo_ids"]) == 2
    for photo in body["photo_ids"]:
        assert api(inspector).get(f"{M}files/{photo}/").status_code == 200


def test_nobody_reads_another_areas_case(issued, inspector, person, make_other_zone):
    reg = issued["reg"]
    pk = send(inspector, form("vehicle", reg.vehicle_id)).json()["case_id"]
    outsider = person("officer", zone=make_other_zone)

    assert api(outsider).get(f"{M}cases/{pk}/").status_code in (403, 404)
    out = api(outsider).get(f"{M}cases/", {"mine": "0"})
    assert out.status_code == 403 or out.json()["count"] == 0


def test_tasks_are_the_officers_own_open_ones(
    world, submitted_application, person, make_other_zone
):
    officer = person("police_inspector")
    expected = {str(t.pk) for t in visible_tasks(officer, "unclaimed")}
    assert expected

    body = api(officer).get(f"{M}tasks/").json()

    assert {t["id"] for t in body["results"]} == expected
    task = body["results"][0]
    assert task["web_url"].startswith("http")
    assert task["web_url"].endswith(f"/officer/approvals/{task['id']}")
    outsider = person("police_inspector", zone=make_other_zone)
    assert api(outsider).get(f"{M}tasks/").json()["results"] == []


def test_without_a_role_every_page_is_refused(django_user_model):
    nobody = django_user_model.objects.create_user(
        "x@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    for path in ("dashboard/", "cases/", "tasks/"):
        assert api(nobody).get(f"{M}{path}").status_code == 403, path
    assert find(nobody, "abc").status_code == 403
