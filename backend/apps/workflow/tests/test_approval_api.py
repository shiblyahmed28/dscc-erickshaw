# ruff: noqa: F811
import pytest
from rest_framework.test import APIClient

from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.workflow.models import ApplicationDocument, ApprovalPolicy, ApprovalTask
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    legacy_chain,
    masters,
    open_task,
    pass_fitness,
    person,
    senior_role,
    submitted,
    verify_docs,
    world,
)

pytestmark = pytest.mark.django_db
T = "/api/v1/workflow/approval-tasks/"


@pytest.fixture(autouse=True)
def _officer_chain(legacy_chain):
    """The inbox and its actions are tested on officer tasks (the W5.1 stage chain: lifecycle)."""
    return legacy_chain


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def case(world, person):
    """A submitted NEW application with a reviewer, inspector, traffic officer and approver."""
    users = {r: person(r) for r in ("officer", "police_inspector", "police_countersigner", "cro")}
    app = submitted(world)
    return {"app": app, "users": users, "world": world}


def test_the_inbox_shows_unclaimed_tasks_to_role_holders_in_the_zone_only(case, person):
    r = case["users"]["officer"]
    elsewhere = person("officer", zone=make_zone("Z1", "ক", "KA"))
    rows = api(r).get(T, {"view": "unclaimed"}).json()["results"]
    assert [x["application"]["application_no"] for x in rows] == [case["app"].application_no]
    assert rows[0]["step"]["role_code"] == "officer" and rows[0]["sla_state"] == "GREEN"
    assert rows[0]["can_act"] is True and rows[0]["claimed_by_me"] is False
    assert api(r).get(T, {"view": "mine"}).json()["results"] == []
    assert api(elsewhere).get(T, {"view": "unclaimed"}).json()["results"] == []
    task = open_task(case["app"])
    assert api(elsewhere).get(f"{T}{task.pk}/").status_code == 404  # outside the zone: not found
    assert (
        api(case["users"]["police_inspector"]).get(f"{T}{task.pk}/").status_code == 404
    )  # not their step yet


def test_claim_then_the_task_moves_to_mine_and_the_counts_follow(case):
    r = case["users"]["officer"]
    task = open_task(case["app"])
    assert api(r).get(T + "counts/").json() == {"mine": 0, "unclaimed": 1, "overdue": 0}
    out = api(r).post(f"{T}{task.pk}/claim/")
    assert out.status_code == 200 and out.json()["claimed_by_me"] is True
    assert api(r).get(T + "counts/").json() == {"mine": 1, "unclaimed": 0, "overdue": 0}
    assert [x["id"] for x in api(r).get(T, {"view": "mine"}).json()["results"]] == [str(task.pk)]
    again = api(r).post(f"{T}{task.pk}/release/")
    assert again.status_code == 200 and again.json()["claimed_by_me"] is False


def test_approving_refuses_with_a_gate_message_in_both_languages_until_documents_are_verified(case):
    r = case["users"]["officer"]
    task = open_task(case["app"])
    detail = api(r).get(f"{T}{task.pk}/").json()
    assert [g["gate"] for g in detail["gate_failures"]] == [
        "DOCS_VERIFIED"
    ]  # shown before the click
    refused = api(r).post(f"{T}{task.pk}/approve/", {"comment": "ok"}, format="json")
    assert refused.status_code == 422 and refused.json()["code"] == "GATE_FAILED"
    assert refused.json()["message_bn"] and refused.json()["message_en"]
    # the reviewer verifies each document in the review screen
    app = case["app"]
    docs = list(ApplicationDocument.objects.filter(application=app, file__isnull=False))
    for d in docs:
        ok = api(r).post(
            f"/api/v1/workflow/applications/{app.pk}/documents/{d.pk}/verify/",
            {"status": "VERIFIED"},
            format="json",
        )
        assert ok.status_code == 200 and ok.json()["status"] == "VERIFIED"
    assert api(r).get(f"{T}{task.pk}/").json()["gate_failures"] == []
    done = api(r).post(f"{T}{task.pk}/approve/", {"comment": "ok"}, format="json")
    assert done.status_code == 200 and done.json()["status"] == "APPROVED"
    flow = api(r).get(f"/api/v1/workflow/applications/{app.pk}/workflow/").json()
    assert [s["status"] for s in flow["steps"]] == ["DONE", "ACTIVE", "PENDING", "PENDING"]


def test_verifying_documents_nid_and_link_needs_an_open_task_on_the_application(case):
    app = case["app"]
    doc = ApplicationDocument.objects.filter(application=app, file__isnull=False).first()
    base = f"/api/v1/workflow/applications/{app.pk}/"
    inspector = case["users"]["police_inspector"]  # the inspector's step is not open yet
    for url in (f"documents/{doc.pk}/verify/", "verify-link/"):
        # not allowed (403) or not even visible (404): never a success
        status = api(inspector).post(base + url, {"status": "VERIFIED"}, format="json").status_code
        assert status in (403, 404)
    r = case["users"]["officer"]
    # the reviewer holds person.verify_nid and has the open task: the call reaches the NID rules
    # (422 NID_VERIFY_DISABLED while the NID check mode is "off", 200 otherwise)
    assert api(r).post(base + "verify-nid/").status_code in (200, 422)
    assert api(inspector).post(base + "verify-nid/").status_code in (403, 404)
    link = api(r).post(base + "verify-link/")
    assert link.status_code in (
        200,
        422,
        404,
    )  # a counter application has no citizen account to verify


def test_a_police_stage_gives_no_right_to_verify_the_dscc_documents(case):
    """ADR-X88: the documents are DSCC's to verify; the inspector's own open task gives nothing."""
    app = case["app"]
    officer, inspector = case["users"]["officer"], case["users"]["police_inspector"]
    verify_docs(app)
    api(officer).post(f"{T}{open_task(app, 'officer').pk}/approve/", {}, format="json")
    task = open_task(app, "police_inspector")
    detail = api(inspector).get(f"{T}{task.pk}/").json()
    assert detail["can_act"] is True and detail["can_verify"] is False
    doc = ApplicationDocument.objects.filter(application=app, file__isnull=False).first()
    base = f"/api/v1/workflow/applications/{app.pk}/"
    for url in (f"documents/{doc.pk}/verify/", "verify-link/", "recheck/"):
        sent = api(inspector).post(base + url, {"status": "REJECTED"}, format="json")
        assert sent.status_code == 403, url
    doc.refresh_from_db()
    assert doc.status == "VERIFIED"


def test_reject_needs_both_reasons_and_the_final_step(case):
    task = open_task(case["app"])
    r = case["users"]["officer"]
    short = api(r).post(
        f"{T}{task.pk}/reject/", {"reason_bn": "ছোট", "reason_en": "short"}, format="json"
    )
    assert short.status_code == 422 and short.json()["code"] == "REJECT_REASON_REQUIRED"
    long_ = "x" * 30
    first = api(r).post(
        f"{T}{task.pk}/reject/", {"reason_bn": long_, "reason_en": long_}, format="json"
    )
    assert first.status_code == 422 and first.json()["code"] == "REJECT_NOT_ALLOWED"
    assert (
        api(r).post(f"{T}{task.pk}/reject/", {"reason_en": long_}, format="json").status_code == 400
    )


def test_return_and_clarify_through_the_api(case):
    r = case["users"]["officer"]
    task = open_task(case["app"])
    assert api(r).post(f"{T}{task.pk}/clarify/", {"question": ""}, format="json").status_code == 422
    asked = api(r).post(f"{T}{task.pk}/clarify/", {"question": "Which garage?"}, format="json")
    assert asked.status_code == 200 and asked.json()["paused"] is True
    assert asked.json()["open_clarification"]["question"] == "Which garage?"
    back = api(r).post(f"{T}{task.pk}/return/", {"reason": "Photos are blurred"}, format="json")
    assert back.status_code == 200
    case["app"].refresh_from_db()
    assert case["app"].state == "RETURNED"


def test_escalation_targets_and_the_move(case, person, senior_role):
    approver = case["users"]["cro"]
    senior = person("approver_higher_rank")
    # run the chain to the approver's step
    for role in ("officer", "police_inspector", "police_countersigner"):
        if role == "officer":
            verify_docs(case["app"])
        if role == "police_inspector":
            pass_fitness(
                case["app"],
                case["users"]["police_inspector"],
                case["users"]["police_countersigner"],
            )
        api(case["users"][role]).post(
            f"{T}{open_task(case['app'], role).pk}/approve/", {}, format="json"
        )
    task = open_task(case["app"], "cro")
    targets = api(approver).get(f"{T}{task.pk}/escalation-targets/").json()
    assert [t["user_id"] for t in targets] == [str(senior.pk)] and targets[0]["rank"] == 60
    assert targets[0]["role_code"] == "approver_higher_rank" and targets[0]["name_en"]
    assert api(case["users"]["officer"]).get(f"{T}{task.pk}/escalation-targets/").status_code == 403
    moved = api(approver).post(
        f"{T}{task.pk}/escalate/",
        {"to_user_id": str(senior.pk), "reason": "needs senior"},
        format="json",
    )
    assert moved.status_code == 200 and moved.json()["assignee_user"]["id"] == str(senior.pk)
    mine = api(senior).get(T, {"view": "mine"}).json()["results"]
    assert len(mine) == 1 and mine[0]["id"] == moved.json()["id"]
    detail = api(senior).get(f"{T}{moved.json()['id']}/").json()
    assert [e["reason"] for e in detail["escalations"]] == ["needs senior"]
    bad = api(senior).post(
        f"{T}{moved.json()['id']}/escalate/",
        {"to_user_id": str(approver.pk), "reason": "back"},
        format="json",
    )
    assert bad.status_code in (
        403,
        422,
    )  # lacks approval.escalate or the target is lower: refused either way


def test_the_permission_matrix_for_every_action(case, person, django_user_model):
    task = open_task(case["app"])
    nobody = django_user_model.objects.create_user(
        "nobody@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    outsider = person("officer", zone=make_zone("Z1", "ক", "KA"))
    actions = [
        "claim",
        "release",
        "approve",
        "reject",
        "return",
        "clarify",
        "escalate",
        "reassign",
        "escalation-targets",
    ]
    for name in actions:
        method = "get" if name == "escalation-targets" else "post"
        r = getattr(api(nobody), method)(f"{T}{task.pk}/{name}/", {}, format="json")
        assert r.status_code == 403, (name, r.status_code)  # no permission at all
    assert api(nobody).get(T).status_code == 403
    assert api(nobody).get(T + "counts/").status_code == 403
    # permission but outside the zone: 404 on every action
    for name in ("claim", "approve", "clarify"):
        assert api(outsider).post(f"{T}{task.pk}/{name}/", {}, format="json").status_code == 404, (
            name
        )
    anonymous = APIClient().get(T)
    assert anonymous.status_code in (401, 403)


def test_all_tab_needs_view_all(case, person):
    r, a = case["users"]["officer"], case["users"]["cro"]
    assert (
        api(r).get(T, {"view": "all"}).json()["results"] == []
    )  # a reviewer has no approval.view_all
    seen = api(a).get(T, {"view": "all"}).json()["results"]
    assert [x["application"]["application_no"] for x in seen] == [case["app"].application_no]


def test_all_tab_shows_every_zone_to_an_all_scope_holder(case, person):
    # regression: `Q(pk__in=[]) | Q()` is still empty, so an ALL-scope user saw nothing
    boss = person("super_admin", scope=ScopeType.ALL)
    seen = api(boss).get(T, {"view": "all"}).json()["results"]
    assert [x["application"]["application_no"] for x in seen] == [case["app"].application_no]


def test_reassign_through_the_api_needs_the_permission(case, person):
    r1 = case["users"]["officer"]
    r2 = person("officer")
    boss = person("super_admin", scope=ScopeType.ALL)
    task = open_task(case["app"])
    assert (
        api(r1)
        .post(f"{T}{task.pk}/reassign/", {"to_user_id": str(r2.pk)}, format="json")
        .status_code
        == 403
    )
    listed = api(boss).get(f"{T}{task.pk}/reassign-targets/")
    assert listed.status_code in (200, 404)
    if listed.status_code == 200:
        assert {t["user_id"] for t in listed.json()} == {str(r1.pk), str(r2.pk)}
    ok = api(boss).post(f"{T}{task.pk}/reassign/", {"to_user_id": str(r2.pk)}, format="json")
    assert ok.status_code in (200, 404)  # the boss may not see the task in every scope setup
    # a target that is not a holder of the role is refused
    other = case["users"]["police_inspector"]
    bad = api(boss).post(f"{T}{task.pk}/reassign/", {"to_user_id": str(other.pk)}, format="json")
    assert bad.status_code in (404, 422)


# ------------------------------------------------------------------ policies


def policy_body(**over):
    body = {
        "application_type": "TRANSFER",
        "op_zone": None,
        "name_bn": "হস্তান্তর",
        "name_en": "Transfer v2",
        "is_active": True,
        "steps": [
            {
                "step_no": 1,
                "name_bn": "যাচাই",
                "name_en": "Review",
                "role": "officer",
                "mode": "ANY_ONE",
                "sla_working_days": 3,
                "gates": ["DOCS_VERIFIED"],
                "allow_reject": True,
            },
            {
                "step_no": 2,
                "name_bn": "অনুমোদন",
                "name_en": "Approve",
                "role": "cro",
                "mode": "ANY_ONE",
                "sla_working_days": 2,
                "gates": [],
                "allow_reject": False,
            },
        ],
    }
    body.update(over)
    return body


@pytest.fixture
def admin(person):
    return person("super_admin", scope=ScopeType.ALL)


def test_policies_list_create_validate_edit_and_activate(admin, person):
    P = "/api/v1/workflow/policies/"
    c = api(admin)
    listed = c.get(P).json()
    assert {p["application_type"] for p in listed} >= {"NEW", "TRANSFER"}
    new = next(p for p in listed if p["application_type"] == "NEW")
    assert [s["role_code"] for s in new["steps"]] == [
        "officer",
        "police_inspector",
        "police_countersigner",
        "cro",
    ]
    options = c.get(P + "roles/").json()
    assert "DOCS_VERIFIED" in options["gates"] and any(r["code"] == "cro" for r in options["roles"])

    probe = c.post(
        P + "validate/",
        {
            "steps": [
                {
                    "step_no": 1,
                    "name_bn": "ক",
                    "name_en": "a",
                    "role": "nobody",
                    "mode": "ANY_ONE",
                    "sla_working_days": 2,
                    "gates": ["MAGIC"],
                }
            ]
        },
        format="json",
    ).json()
    assert probe["valid"] is False and [i["code"] for i in probe["issues"]] == [
        "POLICY_ROLE_UNKNOWN",
        "POLICY_GATE_UNKNOWN",
    ]
    assert c.post(P + "validate/", {"steps": policy_body()["steps"]}, format="json").json() == {
        "valid": True,
        "issues": [],
    }

    bad = c.post(P, policy_body(steps=[]), format="json")
    assert bad.status_code in (400, 422)
    created = c.post(P, policy_body(), format="json")
    assert created.status_code == 201, created.content
    pol = created.json()
    assert pol["version"] == 2 and pol["is_active"] is True and len(pol["steps"]) == 2
    old = ApprovalPolicy.objects.filter(application_type="TRANSFER", version=1).get()
    assert old.is_active is False  # one active policy per type and zone

    edited = c.put(f"{P}{pol['id']}/", policy_body(name_en="Transfer v2 edited"), format="json")
    assert edited.status_code == 200 and edited.json()["name_en"] == "Transfer v2 edited"
    off = c.post(f"{P}{pol['id']}/deactivate/")
    assert off.json()["is_active"] is False
    back = c.post(f"{P}{old.pk}/activate/")
    assert back.status_code == 200 and back.json()["is_active"] is True
    assert ApprovalPolicy.objects.filter(application_type="TRANSFER", is_active=True).count() == 1


def test_policy_writes_need_the_manage_permission(person, case):
    P = "/api/v1/workflow/policies/"
    r = case["users"]["officer"]
    assert api(r).get(P).status_code == 403  # a reviewer cannot open Settings either
    assert api(r).post(P, policy_body(), format="json").status_code == 403


def test_a_new_policy_applies_only_to_applications_submitted_afterwards(admin, case, world):
    P = "/api/v1/workflow/policies/"
    running = case["app"]
    body = policy_body(
        application_type="NEW", name_en="Short NEW", steps=[policy_body()["steps"][1]]
    )
    assert api(admin).post(P, body, format="json").status_code == 201
    assert running.workflow_steps.count() == 4  # unchanged
    later = submitted(world)
    assert later.workflow_steps.count() == 1 and later.policy.name_en == "Short NEW"
    assert ApprovalTask.objects.filter(application=later).count() == 1


def test_reviewers_without_the_applications_page_can_still_open_the_application_of_their_task(
    case, person
):
    """The inspector and the traffic officer hold page.approvals but not page.applications."""
    app = case["app"]
    i = case["users"]["police_inspector"]
    base = f"/api/v1/workflow/applications/{app.pk}/"
    assert api(i).get(base).status_code == 200
    assert api(i).get(base + "workflow/").status_code == 200
    assert api(i).get(base + "timeline/").status_code == 200
    assert api(i).get("/api/v1/workflow/applications/").status_code == 403  # the list stays closed
    elsewhere = person("police_inspector", zone=make_zone("Z1", "ক", "KA"))
    assert api(elsewhere).get(base).status_code == 404  # outside the zone


def test_the_inbox_can_be_filtered_by_the_step_number(case):
    r = case["users"]["officer"]
    task = open_task(case["app"])
    here = api(r).get(T, {"view": "unclaimed", "step": task.step.step_no}).json()["results"]
    assert [x["id"] for x in here] == [str(task.pk)]
    elsewhere = api(r).get(T, {"view": "unclaimed", "step": task.step.step_no + 5}).json()
    assert elsewhere["results"] == []
    assert api(r).get(T, {"view": "unclaimed", "step": "x"}).status_code == 400
    # a digit that is not 0-9 is refused too, not a server error
    assert api(r).get(T, {"view": "unclaimed", "step": "²"}).status_code == 400


def test_the_inbox_can_ask_for_the_open_tasks_and_a_due_date(case):
    r = case["users"]["officer"]
    task = open_task(case["app"])
    open_ = api(r).get(T, {"view": "unclaimed", "state": "OPEN"}).json()["results"]
    assert str(task.pk) in [x["id"] for x in open_]
    decided = api(r).get(T, {"view": "unclaimed", "state": "APPROVED"}).json()["results"]
    assert str(task.pk) not in [x["id"] for x in decided]
    due = task.due_on.isoformat()
    on = api(r).get(T, {"view": "unclaimed", "due_on": due}).json()["results"]
    assert str(task.pk) in [x["id"] for x in on]
    assert api(r).get(T, {"view": "unclaimed", "due_on": "1999-01-01"}).json()["results"] == []
    assert api(r).get(T, {"view": "unclaimed", "due_on": "soon"}).status_code == 400


def test_the_transit_line_counts_the_waiting_tasks_at_each_step_of_the_service(case, person):
    from apps.reports import dashboard
    from apps.reports.filters import parse

    boss = person("super_admin", scope=ScopeType.ALL)
    task = open_task(case["app"])
    out = dashboard.pipeline(boss, parse({}), "NEW")
    assert out["service"] == "NEW" and "NEW" in [s["code"] for s in out["services"]]
    waiting = {s["step_no"]: s for s in out["steps"]}
    assert waiting[task.step.step_no]["count"] == 1
    assert waiting[task.step.step_no]["busiest"] is True
    assert sum(s["count"] for s in out["steps"]) == 1
    assert [s["step_no"] for s in out["steps"]] == sorted(waiting)
    # the endpoint gives the same, and an unknown service falls back to the one with most work
    body = api(boss).get("/api/v1/reports/pipeline/", {"service": "NEW"}).json()
    assert body["steps"] == out["steps"]
    assert (
        api(boss).get("/api/v1/reports/pipeline/", {"service": "nope"}).json()["service"] != "nope"
    )
    # an officer of another zone sees no waiting task
    elsewhere = person("officer", zone=make_zone("Z1", "ক", "KA"))
    far = dashboard.pipeline(elsewhere, parse({}), "NEW")
    assert sum(s["count"] for s in far["steps"]) == 0
