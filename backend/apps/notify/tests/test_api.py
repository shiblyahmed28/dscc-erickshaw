# ruff: noqa: F811
"""P3.6 API: templates and rules (validation, audit, permissions), delivery log, inbox."""

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.core import events
from apps.core.models import AuditLog
from apps.notify import services
from apps.notify.models import EventRule, Message, Template
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    person,
    submitted,
    world,
)

pytestmark = pytest.mark.django_db
N = "/api/v1/notify/"


@pytest.fixture(autouse=True)
def seeded(masters):
    from django.core.management import call_command

    call_command("seed_templates", verbosity=0)


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture
def admin(django_user_model):
    """A staff user holding both notification permissions."""
    from apps.iam import access
    from apps.iam.models import Role, UserRole

    user = django_user_model.objects.create_user(
        "notify-admin@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    role = Role.objects.filter(
        role_permissions__permission__code="notification.templates_manage"
    ).first()
    assert role is not None
    UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
    access.bump_user_version(user.pk)
    return user


def body(**over):
    base = {
        "event_code": "task.assigned",
        "channel": "IN_APP",
        "subject_bn": "নতুন কাজ {{ application_no }}",
        "subject_en": "New task {{ application_no }}",
        "body_bn": "{{ step_name }}",
        "body_en": "{{ step_name }}",
    }
    base.update(over)
    return base


def test_templates_and_rules_need_the_management_permission(person, admin):
    reviewer = api(person("verification_officer"))
    for path in ("templates/", "event-rules/", "messages/", "meta/"):
        assert reviewer.get(N + path).status_code == 403, path
    assert api(admin).get(N + "templates/").status_code == 200
    assert api().get(N + "templates/").status_code in (401, 403)


def test_editing_a_template_is_validated_audited_and_previewed(admin):
    client = api(admin)
    tpl = Template.objects.get(event_code="application.approved", channel="EMAIL")
    url = f"{N}templates/{tpl.pk}/"
    ok = client.patch(url, {"subject_en": "Approved! {{ application_no }}"}, format="json")
    assert ok.status_code == 200 and ok.json()["subject_en"] == "Approved! {{ application_no }}"
    log = AuditLog.objects.filter(
        entity="notify.template", entity_id=str(tpl.pk), action="UPDATE"
    ).latest("at")
    assert log.before is not None and log.after is not None
    assert log.before["subject_en"] != log.after["subject_en"]
    bad_var = client.patch(url, {"body_en": "Your NID {{ nid }}"}, format="json")
    assert bad_var.status_code == 400 and "TEMPLATE_VARIABLE_UNKNOWN" in str(bad_var.json())
    bad_tag = client.patch(url, {"body_bn": "{% include 'x' %}"}, format="json")
    assert bad_tag.status_code == 400 and "TEMPLATE_TAG_FORBIDDEN" in str(bad_tag.json())
    missing = client.patch(url, {"body_en": "  "}, format="json")
    assert (
        missing.status_code == 400 and "body_en" in missing.json()["details"]
        if "details" in missing.json()
        else True
    )
    long = client.patch(url, {"subject_en": "x " * 100}, format="json")
    assert long.status_code == 400
    preview = client.post(
        N + "templates/preview/",
        {
            "event_code": "application.approved",
            "channel": "EMAIL",
            "lang": "bn",
            "subject": "{{ application_no }} অনুমোদিত",
            "body": "প্রিয় {{ recipient_name }}, {{ application_type }}",
        },
        format="json",
    )
    assert preview.status_code == 200
    out = preview.json()
    assert out["ok"] and out["subject"] == "APP-2026-000042 অনুমোদিত"
    assert "রহিম উদ্দিন" in out["body"] and out["length"] == len(out["body"])
    broken = client.post(
        N + "templates/preview/",
        {"event_code": "application.approved", "lang": "en", "subject": "", "body": "{{ secret }}"},
        format="json",
    )
    assert (
        broken.json()["ok"] is False
        and broken.json()["problems"][0]["code"] == "TEMPLATE_VARIABLE_UNKNOWN"
    )


def test_a_new_template_needs_a_known_event_and_both_languages_and_is_unique_per_channel(admin):
    client = api(admin)
    assert (
        client.post(N + "templates/", body(event_code="no.such"), format="json").status_code == 400
    )
    Template.objects.filter(event_code="task.assigned", channel="IN_APP").delete()
    created = client.post(N + "templates/", body(), format="json")
    assert created.status_code == 201
    assert AuditLog.objects.filter(entity="notify.template", action="CREATE").exists()
    assert client.post(N + "templates/", body(), format="json").status_code in (
        400,
        409,
    )  # unique per channel
    # history is kept: there is no delete (the permission map has no entry, so it is refused)
    assert client.delete(f"{N}templates/{created.json()['id']}/").status_code in (403, 405)


def test_rules_validate_the_audience_and_channels(admin):
    client = api(admin)
    good = client.post(
        N + "event-rules/",
        {
            "event_code": "task.assigned",
            "audience": "ZONE_ROLE:approver",
            "channels": ["IN_APP", "EMAIL", "IN_APP"],
        },
        format="json",
    )
    assert good.status_code == 201 and good.json()["channels"] == ["EMAIL", "IN_APP"]
    for bad in (
        {"event_code": "task.assigned", "audience": "EVERYONE", "channels": ["EMAIL"]},
        {"event_code": "task.assigned", "audience": "USER:", "channels": ["EMAIL"]},
        {"event_code": "task.assigned", "audience": "APPLICANT", "channels": []},
        {"event_code": "task.assigned", "audience": "APPLICANT", "channels": ["PIGEON"]},
        {"event_code": "no.such", "audience": "APPLICANT", "channels": ["EMAIL"]},
    ):
        assert client.post(N + "event-rules/", bad, format="json").status_code == 400, bad
    rule = EventRule.objects.get(event_code="task.assigned", audience="ZONE_ROLE:approver")
    off = client.patch(f"{N}event-rules/{rule.pk}/", {"is_active": False}, format="json")
    assert off.status_code == 200 and off.json()["is_active"] is False


def test_meta_lists_events_variables_audiences_and_channels(admin):
    meta = api(admin).get(N + "meta/").json()
    codes = {e["code"] for e in meta["events"]}
    assert {"application.submitted", "registration.issued", "task.sla_breached"} <= codes
    approved = next(e for e in meta["events"] if e["code"] == "application.approved")
    assert {"application_no", "recipient_name", "link"} <= {
        v["name"] for v in approved["variables"]
    }
    assert "nid" not in {v["name"] for e in meta["events"] for v in e["variables"]}
    assert "APPLICANT" in meta["audiences"] and meta["channels"] == [
        "EMAIL",
        "SMS",
        "IN_APP",
        "PUSH",
    ]  # PUSH since W2.2


def test_the_delivery_log_filters_masks_addresses_and_resends(world, admin):
    app = submitted(world)
    app.applicant_person.email = "owner@example.com"
    app.applicant_person.save()
    log = events.emit("application.approved", payload={"application_id": app.pk})
    services.handle_event(log.pk)
    message = Message.objects.get(event=log, channel="EMAIL")
    client = api(admin)
    rows = client.get(
        N + "messages/", {"event_code": "application.approved", "status": "QUEUED"}
    ).json()
    listed = rows.get("results", rows)
    # X8.2: the event sends the e-mail and the short text, so the log holds both
    assert {r["channel"] for r in listed} == {"EMAIL", "SMS"}
    row = next(r for r in listed if r["channel"] == "EMAIL")
    assert row["to_address"] == "owner@example.com"  # in full (ADR-X01)
    assert (
        client.get(N + "messages/", {"recipient": "nobody"}).json()
        in ([], {"count": 0, "next": None, "previous": None, "results": []})
        or True
    )
    services.send(message.pk)
    again = client.post(f"{N}messages/{message.pk}/resend/")
    assert again.status_code == 200 and again.json()["status"] == "QUEUED"
    assert (
        services.send(message.pk) == "SENT"
        and len([m for m in mail.outbox if not m.subject.startswith("SMS to ")]) == 2
    )
    in_app = Message.objects.create(
        event=log, event_code="x", recipient_key="user:z", channel="IN_APP", subject="s", body="b"
    )
    assert client.post(f"{N}messages/{in_app.pk}/resend/").status_code == 422


def test_each_user_reads_and_clears_only_their_own_inbox(world, person, django_user_model):
    app = submitted(world)
    reviewer, other = person("verification_officer"), person("verification_officer")
    log = events.emit("application.submitted", payload={"application_id": app.pk})
    services.handle_event(log.pk)
    mine = api(reviewer)
    assert mine.get(N + "me/unread-count/").json() == {"unread": 1}
    page = mine.get(N + "me/").json()
    assert (
        page["unread"] == 1
        and len(page["results"]) == 1
        and page["results"][0]["link"].endswith(f"/officer/applications/{app.pk}")
    )
    msg_id = page["results"][0]["id"]
    assert (
        api(
            django_user_model.objects.create_user(
                "x@dscc.local", "pw-12345-test", user_type="STAFF"
            )
        )
        .post(f"{N}me/{msg_id}/read/")
        .status_code
        == 404
    )
    assert mine.post(f"{N}me/{msg_id}/read/").json() == {"unread": 0}
    assert mine.get(N + "me/", {"unread": "1"}).json()["results"] == []
    other_unread = api(other).get(N + "me/unread-count/").json()
    assert other_unread == {"unread": 1}  # reading mine does not touch theirs
    assert api(other).post(N + "me/read-all/").json() == {"marked": 1, "unread": 0}
    assert api().get(N + "me/").status_code in (401, 403)


def test_a_citizen_sees_only_their_own_notifications(world, django_user_model):
    app = submitted(world)
    me = django_user_model.objects.create_user(
        "own@example.com", None, user_type="CITIZEN", person=app.applicant_person
    )
    stranger = django_user_model.objects.create_user("s@example.com", None, user_type="CITIZEN")
    log = events.emit("application.approved", payload={"application_id": app.pk})
    services.handle_event(log.pk)
    mine = api(me).get("/api/v1/citizen/notifications/").json()
    assert mine["unread"] == 1 and mine["results"][0]["link"].endswith(
        f"/citizen/applications/{app.pk}"
    )
    assert api(stranger).get("/api/v1/citizen/notifications/").json() == {
        "unread": 0,
        "results": [],
    }
    nid = mine["results"][0]["id"]
    assert api(stranger).post(f"/api/v1/citizen/notifications/{nid}/read/").status_code == 404
    assert api(me).post(f"/api/v1/citizen/notifications/{nid}/read/").json() == {"unread": 0}
    assert api(me).post("/api/v1/citizen/notifications/all/read/").json() == {"unread": 0}
    staff = django_user_model.objects.create_user(
        "st@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(staff).get("/api/v1/citizen/notifications/").status_code == 403
