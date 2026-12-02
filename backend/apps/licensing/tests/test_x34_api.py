"""X3.4: the committee API: permissions, who reaches which round and file, citizens."""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import files as core_files
from apps.core.exceptions import BusinessRuleError
from apps.iam.enums import ScopeType
from apps.licensing import appointments, committees
from apps.licensing.models import CommitteeAttachment
from apps.workflow.enums import ApplicationType, DocType
from apps.workflow.models import ApplicationDocument

from .test_x33_appointments import make_app
from .test_x34_committees import paper, round_of, submitted

pytestmark = pytest.mark.django_db
BASE = "/api/v1/licensing/"


def client(user: Any) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def other_committee(rbac_admin, person_of):
    """An active manufacturer committee with one member of its own."""
    committee = committees.save_committee(
        actor=rbac_admin, name_bn="অন্য", name_en="Maker committee", purpose="MANUFACTURER"
    )
    user = person_of("elsewhere")
    committees.add_member(actor=rbac_admin, committee=committee, user_id=user.pk, role="MEMBER")
    return committee, user


def attached(app: Any, actor: Any, n: int, purpose: str = "APPLICATION_DOC") -> Any:
    file = paper(actor, n, purpose)
    ApplicationDocument.objects.create(application=app, doc_type=DocType.MODEL_SPEC, file=file)
    return file


def test_a_member_reads_votes_and_the_chair_decides_over_http(
    rbac_admin,
    trio,
    monkeypatch,
):
    monkeypatch.setattr("apps.licensing.tasks.make_committee_minutes.delay", lambda pk: None)
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    round_ = round_of(app)
    c = client(member)
    listed = c.get(BASE + "committee-rounds/?status=OPEN").json()["results"]
    assert [r["id"] for r in listed] == [str(round_.pk)]
    detail = c.get(f"{BASE}committee-rounds/{round_.pk}/").json()
    assert detail["review"]["application_no"] == app.application_no
    assert detail["review"]["applicant"]["nid"]  # in full, staff (ADR-X01)
    assert detail["can"] == {"vote": True, "decide": False, "secretary": False, "visit": False}
    assert [m["choice"] for m in detail["members"]] == ["", "", ""]
    voted = c.post(
        f"{BASE}committee-rounds/{round_.pk}/vote/", {"choice": "APPROVE"}, format="json"
    )
    assert voted.status_code == 200 and voted.json()["my_vote"] == "APPROVE", voted.content
    # the member holds no right to decide or to do the secretary's work
    refused = c.post(
        f"{BASE}committee-rounds/{round_.pk}/decide/", {"decision": "APPROVE"}, format="json"
    )
    assert refused.status_code == 403
    day = str(timezone.localdate() + timedelta(days=2))
    # a committee_member may be a secretary, but this one is not seated as such
    visit = c.post(f"{BASE}committee-rounds/{round_.pk}/visit/", {"date": day}, format="json")
    assert visit.status_code == 403 and visit.json()["code"] == "ROUND_NOT_MEMBER"
    ok = client(secretary).post(
        f"{BASE}committee-rounds/{round_.pk}/visit/", {"date": day}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["visits"][0]["date"] == day, ok.content
    client(chair).post(
        f"{BASE}committee-rounds/{round_.pk}/vote/", {"choice": "APPROVE"}, format="json"
    )
    decided = client(chair).post(
        f"{BASE}committee-rounds/{round_.pk}/decide/", {"decision": "APPROVE"}, format="json"
    )
    assert decided.status_code == 200, decided.content
    body = decided.json()
    assert body["status"] == "DECIDED" and body["quorum"]["voted"] == 2
    assert body["can"] == {"vote": False, "decide": False, "secretary": False, "visit": False}


def test_members_see_only_their_committees_rounds_and_documents(
    rbac_admin,
    trio,
    other_committee,
    person_of,
):
    _, _, member, _ = trio  # the member-secretary: a Committee organisation user
    assert member.organisation.kind == "COMMITTEE"
    _, elsewhere = other_committee
    app = submitted(rbac_admin)
    round_ = round_of(app)
    spec = attached(app, rbac_admin, 21)
    photo_id = attached(app, rbac_admin, 24, "PERSON_DOC")  # a reused person document
    stray = paper(rbac_admin, 22, "APPLICATION_DOC")  # on no application
    minute = paper(rbac_admin, 25)
    CommitteeAttachment.objects.create(round=round_, file=minute)
    nobody = person_of("seatless")
    for user in (elsewhere, nobody):
        c = client(user)
        assert c.get(BASE + "committee-rounds/").json()["results"] == []
        assert c.get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 404
        assert c.get(f"{BASE}committee-rounds/{round_.pk}/minutes/").status_code == 404
        vote = c.post(
            f"{BASE}committee-rounds/{round_.pk}/vote/", {"choice": "APPROVE"}, format="json"
        )
        assert vote.status_code == 404
        for file in (spec, photo_id, minute):
            assert not core_files.can_access(user, file)
    for file in (spec, photo_id, minute):
        assert core_files.can_access(member, file)
    assert not core_files.can_access(member, stray)
    # a Committee user opens nothing else of the city
    c = client(member)
    for url in (
        "/api/v1/workflow/applications/",
        f"/api/v1/workflow/licence-applications/{app.pk}/",
        BASE + "licences/",
        BASE + "committees/",
    ):
        assert c.get(url).status_code == 403, url


def test_an_ended_seat_closes_the_door(rbac_admin, trio):
    committee, _, _, member = trio
    app = submitted(rbac_admin)
    round_ = round_of(app)
    spec = attached(app, rbac_admin, 23)
    committees.end_member(
        actor=rbac_admin, membership=committee.memberships.get(user=member, to_at__isnull=True)
    )
    assert client(member).get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 404
    assert not core_files.can_access(member, spec)


def test_officers_read_rounds_of_applications_in_their_scope(
    rbac_admin,
    trio,
    django_user_model,
    grant,
):
    from apps.fleet.tests.factories import make_zone

    app = submitted(rbac_admin)
    round_ = round_of(app)
    everywhere = django_user_model.objects.create_user("cro@dscc.local", "pw", user_type="STAFF")
    grant(everywhere, "page.applications")
    zonal = django_user_model.objects.create_user("zonal@dscc.local", "pw", user_type="STAFF")
    grant(
        zonal,
        "page.applications",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[make_zone("Z91").pk],
    )
    detail = client(everywhere).get(f"{BASE}committee-rounds/{round_.pk}/")
    assert detail.status_code == 200
    assert detail.json()["can"] == {
        "vote": False,
        "decide": False,
        "secretary": False,
        "visit": False,
    }
    # a licence application has no zone: a zone officer does not reach it (ADR-X32)
    assert client(zonal).get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 404


def test_the_committee_screens_are_for_administrators_of_all_the_city(
    rbac_admin,
    person_of,
    django_user_model,
    grant,
):
    from apps.fleet.tests.factories import make_zone

    body = {"name_bn": "ক", "name_en": "A", "purpose": "MODEL"}
    scoped = django_user_model.objects.create_user("w@dscc.local", "pw", user_type="STAFF")
    grant(
        scoped,
        "committee.manage",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[make_zone("Z92").pk],
    )
    assert client(scoped).post(BASE + "committees/", body, format="json").status_code == 403
    assert client(scoped).get(BASE + "committees/").status_code == 403
    member = person_of("m1")
    for url in ("committees/", "committee-candidates/"):
        assert client(member).get(BASE + url).status_code == 403, url
    boss = django_user_model.objects.create_user("boss2@dscc.local", "pw", user_type="STAFF")
    grant(boss, "committee.manage")
    c = client(boss)
    made = c.post(BASE + "committees/", body, format="json")
    assert made.status_code == 201, made.content
    pk = made.json()["id"]
    assert c.post(BASE + "committees/", body, format="json").status_code == 409
    chair = person_of("c1", "committee_chair")
    names = {r["email"]: r for r in c.get(BASE + "committee-candidates/").json()}
    assert names[chair.email]["can_chair"] and not names[member.email]["can_chair"]
    seated = c.post(
        f"{BASE}committees/{pk}/members/", {"user": str(chair.pk), "role": "CHAIR"}, format="json"
    )
    assert seated.status_code == 201, seated.content
    seat = seated.json()["members"][0]
    assert seat["role"] == "CHAIR" and seat["organisation_kind"] == "COMMITTEE"
    ended = c.post(f"{BASE}committees/{pk}/members/{seat['id']}/end/")
    assert ended.status_code == 200 and ended.json()["members"] == []
    off = c.patch(f"{BASE}committees/{pk}/", {"is_active": False}, format="json")
    assert off.status_code == 200 and off.json()["is_active"] is False


def test_a_citizen_reaches_none_of_it(rbac_admin, trio, django_user_model):
    round_ = round_of(submitted(rbac_admin))
    citizen = django_user_model.objects.create_user("c@example.com", None, user_type="CITIZEN")
    c = client(citizen)
    for url in ("committees/", "committee-candidates/", "committee-rounds/"):
        assert c.get(BASE + url).status_code == 403, url
    assert c.get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 403


def test_the_minutes_wait_for_the_decision_and_are_audited(
    rbac_admin,
    trio,
    monkeypatch,
):
    from apps.core import storage
    from apps.core.models import AuditLog

    monkeypatch.setattr("apps.licensing.tasks.make_committee_minutes.delay", lambda pk: None)
    monkeypatch.setattr(
        storage, "presign_get", lambda key, name, **kw: ("https://files/m", timezone.now())
    )
    _, chair, secretary, _ = trio
    round_ = round_of(submitted(rbac_admin))
    url = f"{BASE}committee-rounds/{round_.pk}/minutes/"
    early = client(chair).get(url)
    assert early.status_code == 422 and early.json()["code"] == "ROUND_NOT_DECIDED"
    for user in (chair, secretary):
        committees.vote(actor=user, round=round_, choice="APPROVE")
    committees.decide(actor=chair, round=round_, decision="APPROVE")
    got = client(secretary).get(url)
    assert got.status_code == 200 and got.json()["url"] == "https://files/m", got.content
    round_.refresh_from_db()
    # owned by nobody: opening it first must not give a lasting right to download it
    assert round_.minutes_file is not None and round_.minutes_file.uploaded_by is None
    assert not core_files.can_access(secretary, round_.minutes_file)
    assert AuditLog.objects.filter(
        entity="licensing.committee_round", entity_id=str(round_.pk), action="EXPORT"
    ).exists()


# ------------------------------------------------------------------ in-session review


def test_a_committee_seat_never_gives_a_city_wide_reach(
    rbac_admin, trio, person_of, django_user_model, grant
):
    """H1: DSCC and Police users may hold a committee role; it must not open every
    application's appointments and checklists to them."""
    from apps.iam.selectors import effective_access

    call_command("seed_checklist_templates", verbosity=0)
    _, _, _, dscc_member = trio
    police_member = person_of("police", org="POLICE")
    external = person_of("outside")
    unrelated = make_app(rbac_admin, ApplicationType.GARAGE_LICENCE)
    visit = appointments.schedule(
        actor=rbac_admin,
        application=unrelated,
        purpose="SITE_VISIT",
        day=timezone.localdate() + timedelta(days=1),
    )
    for user in (dscc_member, police_member, external):
        access = effective_access(user)
        assert access.has("page.appointments") and not access.scopes_for("page.appointments")
        assert not access.scopes_for("checklist.fill")
        c = client(user)
        assert c.get(BASE + "appointments/").json()["results"] == []
        assert c.get(f"{BASE}appointments/{visit.pk}/").status_code == 404
        assert c.get(BASE + "checklist-runs/").json()["results"] == []
        start = {"application": str(unrelated.pk), "kind": "GARAGE_SITE"}
        assert c.post(BASE + "checklist-runs/", start, format="json").status_code == 404
    # the person's own role still gives its own reach
    grant(dscc_member, "page.appointments")
    assert effective_access(dscc_member).is_all("page.appointments")


def test_an_ended_seat_takes_the_visit_away_too(rbac_admin, trio):
    """M1: the assignment that came with the seat ends with it."""
    call_command("seed_checklist_templates", verbosity=0)
    committee, _, secretary, member = trio
    app = submitted(rbac_admin)
    round_ = round_of(app)
    visit = committees.schedule_visit(
        actor=secretary, round=round_, day=timezone.localdate() + timedelta(days=2)
    )
    start = {"application": str(app.pk), "kind": "FACTORY"}
    c = client(member)
    assert c.get(f"{BASE}appointments/{visit.pk}/").status_code == 200
    committees.end_member(
        actor=rbac_admin, membership=committee.memberships.get(user=member, to_at__isnull=True)
    )
    assert member not in visit.officers.all()
    assert visit.history.filter(reason="COMMITTEE_SEAT_ENDED").exists()
    assert c.get(f"{BASE}appointments/{visit.pk}/").status_code == 404
    assert c.post(BASE + "checklist-runs/", start, format="json").status_code == 404

    # a visit that is over keeps who attended, and opens nothing either
    committees.add_member(actor=rbac_admin, committee=committee, user_id=member.pk, role="MEMBER")
    visit.officers.add(member)
    type(visit).objects.filter(pk=visit.pk).update(status="DONE")
    assert c.get(f"{BASE}appointments/{visit.pk}/").status_code == 200
    committees.end_member(
        actor=rbac_admin, membership=committee.memberships.get(user=member, to_at__isnull=True)
    )
    assert member in visit.officers.all()
    assert c.get(f"{BASE}appointments/{visit.pk}/").status_code == 404


# ------------------------------------------------------------------ retiring a committee


def test_retiring_a_committee_ends_its_seats_and_what_they_opened(rbac_admin, trio, monkeypatch):
    """Decided 2026-12-02 (ADR-X34 point 10)."""
    from apps.core.models import AuditLog

    monkeypatch.setattr("apps.licensing.tasks.make_committee_minutes.delay", lambda pk: None)
    committee, chair, secretary, member = trio
    app = submitted(rbac_admin)
    round_ = round_of(app)
    spec = attached(app, rbac_admin, 31)
    visit = committees.schedule_visit(
        actor=secretary, round=round_, day=timezone.localdate() + timedelta(days=2)
    )
    # an open round keeps the committee, and its seats
    with pytest.raises(BusinessRuleError):
        committees.save_committee(actor=rbac_admin, committee=committee, is_active=False)
    assert committee.memberships.filter(to_at__isnull=True).count() == 3

    for user in (chair, secretary):
        committees.vote(actor=user, round=round_, choice="APPROVE")
    committees.decide(actor=chair, round=round_, decision="APPROVE")
    assert client(member).get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 200
    committees.save_committee(actor=rbac_admin, committee=committee, is_active=False)

    assert not committee.memberships.filter(to_at__isnull=True).exists()
    assert committee.memberships.count() == 3  # ended, never deleted
    ended = AuditLog.objects.filter(entity="licensing.committee_membership", action="UPDATE")
    assert ended.count() == 3 and {row.actor_user for row in ended} == {rbac_admin}
    assert not visit.officers.exists()
    for user in (chair, secretary, member):
        c = client(user)
        assert c.get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 404
        assert c.get(f"{BASE}appointments/{visit.pk}/").status_code == 404
        assert not core_files.can_access(user, spec)
    # the decision keeps who sat and how they voted
    round_.refresh_from_db()
    assert [m["name"]["en"] for m in round_.summary["list"]] == ["chair", "secretary", "member"]

    # restoring it seats nobody again
    committees.save_committee(actor=rbac_admin, committee=committee, is_active=True)
    assert not committee.memberships.filter(to_at__isnull=True).exists()
    assert client(member).get(f"{BASE}committee-rounds/{round_.pk}/").status_code == 404
