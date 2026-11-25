# ruff: noqa: F811
"""W2.2: the event catalogue, the notification matrix, the SMS adapter and the push placeholder."""

import re
from pathlib import Path

import pytest
from django.core import mail

from apps.core import events
from apps.core.models import AuditLog, EventLog
from apps.notify import audiences, catalogue, matrix, registration, services
from apps.notify.enums import MessageStatus
from apps.notify.models import Device, Event, EventRule, Message, SmsOutbox, Template
from apps.notify.tests.test_api import api
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    submitted,
    world,
)
from integrations.sms import (
    BulkSmsBdSender,
    MockSmsSender,
    NotConfigured,
    SendMySmsSender,
    get_sender,
    sender_name,
)

pytestmark = pytest.mark.django_db
N = "/api/v1/notify/"


@pytest.fixture(autouse=True)
def seeded(masters):
    from django.core.management import call_command

    call_command("seed_templates", verbosity=0)


@pytest.fixture
def admin(django_user_model):
    """A DSCC administrator: holds ``notification.manage`` (the matrix) and the log permission."""
    from apps.iam import access
    from apps.iam.models import Role, UserRole

    user = django_user_model.objects.create_user(
        "matrix-admin@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    UserRole.objects.create(
        user=user, role=Role.objects.get(code="dscc_admin"), scope_type="ALL", scope_ids=[]
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def app(world):
    return submitted(world)


def emit(code, **payload) -> EventLog:
    return events.emit(code, payload=payload)


def _sms_rule(actor, app, *, channels):
    app.applicant_person.mobile = "01712344521"
    app.applicant_person.save()
    matrix.set_cell(
        actor=actor,
        event_code="application.approved",
        audience="APPLICANT",
        channels=channels,
    )


# ------------------------------------------------------------------ the catalogue


def _emitted_codes() -> set[str]:
    root = Path(__file__).resolve().parents[2]  # backend/apps
    found: set[str] = set()
    for path in root.rglob("*.py"):
        if "tests" in path.parts or "migrations" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        found |= set(re.findall(r"""\bemit\(\s*["']([a-z_]+\.[a-z_]+)["']""", text))
    return found


def test_every_code_that_is_emitted_is_registered_and_named():
    emitted = _emitted_codes()
    assert emitted, "the scan found nothing: the pattern is wrong"
    missing = emitted - set(registration.all_codes())
    assert not missing, f"emitted but not in the notification catalogue: {sorted(missing)}"
    assert registration.missing_names() == []
    registration.sync_events()
    rows = {e.code: e for e in Event.objects.filter(is_active=True)}
    assert set(rows) == set(registration.all_codes())
    for row in rows.values():
        assert row.name_bn.strip() and row.name_en.strip() and row.module


def test_emits_with_a_variable_code_are_known_and_their_codes_registered():
    """The scan above reads only literal codes; a file that emits a code held in a variable must be
    listed in ``DYNAMIC_EMITS`` with the codes it can emit (and those must be registered)."""
    from apps.notify.event_names import DYNAMIC_EMITS

    root = Path(__file__).resolve().parents[2]
    dynamic: set[str] = set()
    for path in root.rglob("*.py"):
        if "tests" in path.parts or "migrations" in path.parts or path.name == "events.py":
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"\bevents\.emit\(\s*[A-Za-z_]", text):
            dynamic.add(str(path.relative_to(root)))
    assert dynamic == set(DYNAMIC_EMITS), (
        f"emit calls with a variable code in {sorted(dynamic ^ set(DYNAMIC_EMITS))}: "
        "list them in event_names.DYNAMIC_EMITS"
    )
    registered = set(registration.all_codes())
    for codes in DYNAMIC_EMITS.values():
        assert codes <= registered, sorted(codes - registered)


def test_an_event_that_left_the_code_is_switched_off_not_deleted():
    Event.objects.create(code="old.event", module="old", name_bn="পুরনো", name_en="Old")
    registration.sync_events()
    assert Event.objects.get(code="old.event").is_active is False


# ------------------------------------------------------------------ the matrix


def test_the_matrix_needs_the_matrix_permission_not_just_the_template_one(person, admin):
    from apps.iam.models import Permission

    # only the super admin and the DSCC admin hold it (W2.2)
    holders = set(
        Permission.objects.get(code="notification.manage").role_permissions.values_list(
            "role__code", flat=True
        )
    )
    assert holders == {"super_admin", "dscc_admin"}
    reviewer = api(person("verification_officer"))
    assert reviewer.get(N + "matrix/").status_code == 403
    body = {"event_code": "application.approved", "audience": "APPLICANT", "channels": ["SMS"]}
    assert reviewer.put(N + "matrix/cell/", body, format="json").status_code == 403
    assert api().get(N + "matrix/").status_code in (401, 403)
    assert api(admin).get(N + "matrix/").status_code == 200


def test_the_matrix_lists_events_rows_recipient_columns_and_cells(admin):
    data = api(admin).get(N + "matrix/").json()
    assert {e["code"] for e in data["events"]} == set(registration.all_codes())
    assert [c["audience"] for c in data["columns"]][:4] == [
        "APPLICANT",
        "OWNER",
        "NEW_OWNER",
        "DRIVERS",
    ]
    assert data["channels"] == ["EMAIL", "SMS", "IN_APP", "PUSH"]
    cell = data["cells"]["application.approved|APPLICANT"]
    assert "IN_APP" in cell["channels"]


def test_toggling_sms_makes_the_next_event_send_an_sms_to_the_outbox(admin, world, app):
    _sms_rule(admin, app, channels=["IN_APP", "SMS"])
    assert Template.objects.filter(event_code="application.approved", channel="SMS").exists()
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    sms = Message.objects.get(event=log, channel="SMS")
    assert services.send(sms.pk) == "SENT"
    box = SmsOutbox.objects.get()
    assert box.to == "01712344521" and box.sender == "DSCC" and app.application_no in box.text


def test_switching_a_cell_off_stops_the_messages_and_every_change_is_audited(admin, world, app):
    _sms_rule(admin, app, channels=["SMS"])
    matrix.set_cell(
        actor=admin, event_code="application.approved", audience="APPLICANT", channels=[]
    )
    log = emit("application.approved", application_id=app.pk)
    assert services.handle_event(log.pk) == 0
    rule = EventRule.objects.get(event_code="application.approved", audience="APPLICANT")
    assert rule.is_active is False
    rows = AuditLog.objects.filter(entity="notify.event_rule", entity_id=str(rule.pk))
    assert rows.count() == 2  # the change to SMS and the off switch, each with before and after
    assert rows.exclude(before=None).count() == 2
    assert rows.filter(after__is_active=False).count() == 1


def test_the_matrix_refuses_unknown_events_audiences_and_internal_events(admin):
    for event, audience, code in (
        ("no.such_event", "APPLICANT", "NOTIFY_EVENT_UNKNOWN"),
        ("appeal.letter_failed", "APPLICANT", "NOTIFY_EVENT_UNKNOWN"),  # internal: no text
        ("application.approved", "NOBODY", "NOTIFY_AUDIENCE_UNKNOWN"),
        ("application.approved", "ROLE:", "NOTIFY_AUDIENCE_UNKNOWN"),
    ):
        resp = api(admin).put(
            N + "matrix/cell/",
            {"event_code": event, "audience": audience, "channels": ["SMS"]},
            format="json",
        )
        assert resp.status_code == 422 and resp.json()["code"] == code, (event, audience)


def test_a_role_column_appears_once_a_cell_uses_it(admin):
    matrix.set_cell(
        actor=admin, event_code="application.approved", audience="ROLE:cro", channels=["IN_APP"]
    )
    data = matrix.build()
    column = next(c for c in data["columns"] if c["audience"] == "ROLE:cro")
    assert column["label"]["en"] and column["label"]["bn"]
    assert data["cells"]["application.approved|ROLE:cro"]["channels"] == ["IN_APP"]
    assert any(r["code"] == "cro" for r in data["add_options"]["roles"])


def test_role_and_organisation_audiences_reach_their_users(django_user_model, admin):
    from apps.iam.models import Role, UserRole, organisation_of_kind

    org = organisation_of_kind("POLICE")  # created if an earlier test flushed the seeded one
    officer = django_user_model.objects.create_user(
        "p1@police.test", "pw-12345-test", user_type="STAFF", organisation=org
    )
    other = django_user_model.objects.create_user(
        "d1@dscc.test", "pw-12345-test", user_type="STAFF"
    )
    role = Role.objects.get(code="police_viewer")
    UserRole.objects.create(user=officer, role=role, scope_type="ALL", scope_ids=[])
    ctx = catalogue.EventContext()

    def ids(audience: str) -> list:
        return [r.user.pk for r in audiences.resolve(audience, ctx) if r.user]

    assert ids("ORGANISATION:POLICE") == [officer.pk]
    assert ids("ROLE:police_viewer") == [officer.pk]
    assert other.pk not in ids("ORGANISATION:POLICE")
    assert audiences.resolve("ROLE:no_such_role", ctx) == []


# ------------------------------------------------------------------ the SMS adapter


def test_the_mock_provider_is_the_default_and_the_other_two_are_stubs(settings):
    assert isinstance(get_sender(), MockSmsSender)
    for name, cls in (("bulksmsbd", BulkSmsBdSender), ("sendmysms", SendMySmsSender)):
        settings.SMS_PROVIDER = name
        sender = get_sender()
        assert isinstance(sender, cls)
        with pytest.raises(NotConfigured):
            sender.send("+8801712345678", "x", "DSCC")
    settings.SMS_PROVIDER = "nonsense"
    with pytest.raises(NotConfigured):
        get_sender()


def test_a_provider_that_is_not_set_up_keeps_the_message_queued_with_the_reason(
    admin, world, app, settings
):
    _sms_rule(admin, app, channels=["SMS"])
    settings.SMS_PROVIDER = "bulksmsbd"
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    sms = Message.objects.get(event=log, channel="SMS")
    assert services.send(sms.pk) == "QUEUED"
    sms.refresh_from_db()
    assert sms.attempts == 1 and "NotConfigured" in sms.error
    assert not SmsOutbox.objects.exists()


def test_the_sender_name_defaults_to_dscc_and_is_a_setting():
    from apps.core import settings_registry

    assert sender_name() == "DSCC"
    assert settings_registry.get_def("SMS_SENDER_NAME") is not None


def test_sms_test_english_writes_the_sms_in_english(admin, world, app, settings):
    _sms_rule(admin, app, channels=["SMS"])
    settings.SMS_TEST_ENGLISH = True
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    sms = Message.objects.get(event=log, channel="SMS")
    assert sms.language == "en"


def test_a_template_without_an_english_text_falls_back_to_bangla(admin, world, app, settings):
    _sms_rule(admin, app, channels=["SMS"])
    settings.SMS_TEST_ENGLISH = True
    Template.objects.filter(event_code="application.approved", channel="SMS").update(
        body_en="", subject_en=""
    )
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    sms = Message.objects.get(event=log, channel="SMS")
    assert sms.body.strip()  # the Bangla body was used


def test_the_dev_outbox_page_is_for_the_mock_provider_only(admin, settings):
    SmsOutbox.objects.create(to="+8801712345678", sender="DSCC", text="hello")
    ok = api(admin).get(N + "dev/sms-outbox/")
    assert ok.status_code == 200 and ok.json()["results"][0]["text"] == "hello"
    settings.SMS_PROVIDER = "bulksmsbd"
    assert api(admin).get(N + "dev/sms-outbox/").status_code == 404


def test_the_otp_sms_also_lands_in_the_outbox():
    from apps.iam import otp

    otp.issue(purpose="SIGNUP", channel="SMS", target="+8801712345678")
    assert SmsOutbox.objects.get().to == "+8801712345678"
    assert mail.outbox[-1].subject.startswith("SMS to +8801712345678")


# ------------------------------------------------------------------ push


def test_a_push_message_is_stored_waiting_for_a_device_and_never_sent(
    admin, world, app, django_user_model
):
    owner = app.applicant_person
    django_user_model.objects.create_user(
        "citizen@example.com", None, user_type="CITIZEN", person=owner
    )
    matrix.set_cell(
        actor=admin, event_code="application.approved", audience="APPLICANT", channels=["PUSH"]
    )
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    push = Message.objects.get(event=log, channel="PUSH")
    assert push.status == MessageStatus.PENDING_DEVICE
    assert str(push.pk) not in services.due_ids()
    assert services.send(push.pk) == MessageStatus.PENDING_DEVICE
    with pytest.raises(ValueError):
        services.resend(actor=admin, message=push)


def test_a_push_for_a_person_without_an_account_is_not_stored(admin, world, app):
    matrix.set_cell(
        actor=admin, event_code="application.approved", audience="APPLICANT", channels=["PUSH"]
    )
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    assert not Message.objects.filter(event=log, channel="PUSH").exists()


def test_a_device_is_registered_once_kept_as_a_hash_and_switched_off(django_user_model):
    user = django_user_model.objects.create_user(
        "u@example.com", None, user_type="CITIZEN", full_name_en="U"
    )
    first = services.register_device(
        user=user, platform="ANDROID", token="secret-token", label="Pixel"
    )
    again = services.register_device(user=user, platform="ANDROID", token="secret-token")
    assert first.pk == again.pk and Device.objects.count() == 1
    assert "secret-token" not in first.token_hash and len(first.token_hash) == 64
    assert services.unregister_device(user=user, token="secret-token") is True
    assert Device.objects.get().is_active is False
    assert services.unregister_device(user=user, token="secret-token") is False
    services.register_device(user=user, platform="ANDROID", token="secret-token")
    assert Device.objects.get().is_active is True  # registering again switches it back on


def test_the_device_api_registers_and_removes_for_the_signed_in_user(django_user_model):
    user = django_user_model.objects.create_user("v@example.com", None, user_type="CITIZEN")
    client = api(user)
    body = {"platform": "IOS", "token": "tok-123", "name": "iPhone"}
    assert client.post(N + "me/devices/", body, format="json").status_code == 201
    assert Device.objects.filter(user=user, is_active=True).count() == 1
    assert client.post(N + "me/devices/remove/", body, format="json").json() == {"removed": True}
    assert api().post(N + "me/devices/", body, format="json").status_code in (401, 403)
    assert (
        client.post(N + "me/devices/", {**body, "platform": "PALM"}, format="json").status_code
        == 400
    )
