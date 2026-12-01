import datetime
import decimal
import logging
import uuid

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.core import audit, pii
from apps.core.enums import ActorType, AuditAction
from apps.core.models import AppendOnlyError, AuditLog, RegulatoryRule
from apps.iam.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff(grant):
    user = User.objects.create_user("staff@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "file.upload", "audit.view", "page.audit")
    return user


@pytest.fixture
def citizen():
    return User.objects.create_user("citizen@example.com", "pw-12345-test", user_type="CITIZEN")


def rec(**kw):
    defaults = {
        "actor": None,
        "action": AuditAction.CREATE,
        "entity": "test.thing",
        "entity_id": "1",
    }
    return audit.record(**{**defaults, **kw})


# ---------------------------------------------------------------- snapshot and secrets


def test_snapshot_is_json_safe_and_can_select_fields():
    rule = RegulatoryRule(
        code="MIN_AGE",
        value={"x": decimal.Decimal("1.50")},
        effective_from=datetime.date(2026, 1, 1),
    )
    snap = audit.snapshot(rule)
    assert snap["id"] == str(rule.id) and isinstance(snap["id"], str)
    assert snap["effective_from"] == "2026-01-01"
    assert snap["created_by_id"] is None
    only = audit.snapshot(rule, ["code", "effective_from"])
    assert set(only) == {"code", "effective_from"}
    import json

    json.dumps(snap)  # must not raise


def test_json_safe_converts_every_awkward_type():
    value = {
        "u": uuid.UUID(int=1),
        "d": decimal.Decimal("2.50"),
        "t": datetime.datetime(2026, 1, 2, 3, 4),
        "s": {1, 2},
        "o": object,
    }
    out = audit._json_safe(value)
    assert (
        out["u"] == str(uuid.UUID(int=1))
        and out["d"] == "2.50"
        and out["t"].startswith("2026-01-02")
    )
    assert sorted(out["s"]) == [1, 2] and isinstance(out["o"], str)


def test_secrets_are_redacted_recursively_case_insensitively_and_without_mutating():
    original = {
        "Password": "hunter2-hunter2",
        "name": "Rahim",
        "contact": {"Mobile": "01712345678", "emails": ["rahim@example.com"]},
        "items": [{"otp": "481516", "ok": 1}, "plain"],
        "password_mode": "LINK",  # a word that merely starts with "password" is not a secret
    }
    row = rec(after=original)
    assert row.after["Password"] == "<redacted>" and row.after["name"] == "Rahim"
    assert row.after["contact"] == {"Mobile": "01712345678", "emails": ["rahim@example.com"]}
    assert row.after["items"][0] == {"otp": "<redacted>", "ok": 1}
    assert row.after["items"][1] == "plain" and row.after["password_mode"] == "LINK"
    assert original["Password"] == "hunter2-hunter2"  # input untouched


def test_record_redacts_every_secret_and_keeps_personal_data_in_full():
    """ADR-X01: the audit log hides secrets only. NID, mobile, email and address stay readable."""
    secrets_ = {
        k: "secret-value"
        for k in (
            "password",
            "new_password",
            "secret",
            "client_secret",
            "token",
            "access_token",
            "otp",
            "otp_code",
            "code_hash",
            "api_key",
            "private_key",
            "encryption_key",
            "pepper",
            "national_nid_pepper",
            "pii_hash_pepper",
            "email_host_password",
            "nid_hash",
        )
    }
    personal = {
        "mobile": "01712345678",
        "phone": "01812345678",
        "email": "rahim@example.com",
        "present_address": "বাড়ি ১২, রোড সাত, ধানমন্ডি",
        "permanent_address": "গ্রাম কালিয়া, নড়াইল",
        "status": "ACTIVE",
    }
    row = rec(before={"phone": "01812345678"}, after={**secrets_, **personal})
    assert row.before == {"phone": "01812345678"}
    assert {k: row.after[k] for k in personal} == personal
    assert all(row.after[k] == "<redacted>" for k in secrets_)
    assert "secret-value" not in str(AuditLog.objects.values_list("after", flat=True))


def test_the_secret_list_does_not_depend_on_settings():
    """The list is a constant in ``core/audit.py``: no setting can make the log keep a secret."""
    assert isinstance(audit.SECRET_KEYS, frozenset)
    for key in ("password", "otp", "token", "secret", "national_nid_pepper", "api_key"):
        assert audit.is_secret_key(key) and audit.is_secret_key(key.upper())
    for key in ("mobile", "email", "present_address", "nid", "name_bn", "password_mode"):
        assert not audit.is_secret_key(key)
    from django.conf import settings

    assert not hasattr(settings, "AUDIT_REDACT_FIELDS")  # the old setting is gone


def test_a_nid_is_stored_sealed_and_the_viewer_shows_it_in_full(staff):
    nid = "1987654321098"
    row = rec(actor=staff, after={"nid": nid, "name_bn": "করিম"})
    assert nid not in str(row.after) and set(row.after) == {"nid_sealed", "name_bn"}
    body = api(staff).get(f"/api/v1/core/audit-logs/{row.pk}/").json()
    assert body["after"] == {"nid": nid, "name_bn": "করিম"}


# ---------------------------------------------------------------- record


def test_record_stores_actor_action_entity(staff, citizen):
    row = rec(
        actor=staff,
        action=AuditAction.APPROVE,
        entity="workflow.application",
        entity_id=uuid.UUID(int=5),
    )
    assert (row.actor_user, row.actor_type, row.action) == (staff, ActorType.USER, "APPROVE")
    assert row.entity_id == str(uuid.UUID(int=5))
    assert rec(actor=citizen).actor_type == ActorType.CITIZEN
    system = rec(actor=None)
    assert system.actor_user is None and system.actor_type == ActorType.SYSTEM
    assert rec(actor=staff, actor_type=ActorType.SYSTEM).actor_type == ActorType.SYSTEM


def test_request_context_is_captured_by_the_middleware(settings):
    settings.ROOT_URLCONF = "apps.core.tests.urls_test"
    resp = APIClient().get(
        "/t/audit-probe/",
        HTTP_X_REQUEST_ID="rid-audit-1",
        HTTP_USER_AGENT="pytest-agent/1.0",
        HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9",
        REMOTE_ADDR="10.0.0.2",
    )
    assert resp.status_code == 200
    row = AuditLog.objects.get(entity="probe")  # record() was called WITHOUT a request argument
    assert (row.ip, row.user_agent, row.request_id) == (
        "203.0.113.9",
        "pytest-agent/1.0",
        "rid-audit-1",
    )
    assert audit._context.get() is None  # the contextvar is reset after the request


def test_context_values_reach_the_row():
    token = audit._context.set({"ip": "198.51.100.7", "user_agent": "UA", "request_id": "rid-9"})
    try:
        row = rec()
    finally:
        audit._context.reset(token)
    assert (row.ip, row.user_agent, row.request_id) == ("198.51.100.7", "UA", "rid-9")


def test_record_from_an_explicit_request_object(rf):
    request = rf.get(
        "/", HTTP_USER_AGENT="agent", HTTP_X_FORWARDED_FOR="1.2.3.4, 5.6.7.8", HTTP_X_REQUEST_ID="x"
    )
    request.request_id = "rid-explicit"
    row = rec(request=request)
    assert row.ip == "5.6.7.8" and row.user_agent == "agent" and row.request_id == "rid-explicit"


@pytest.mark.parametrize(
    ("meta", "expected"),
    [
        ({"REMOTE_ADDR": "10.0.0.2"}, "10.0.0.2"),
        # one trusted proxy: the LAST hop is what the proxy saw; the first is client-supplied
        (
            {"REMOTE_ADDR": "10.0.0.2", "HTTP_X_FORWARDED_FOR": "6.6.6.6, 203.0.113.9"},
            "203.0.113.9",
        ),
        ({"REMOTE_ADDR": "10.0.0.2", "HTTP_X_FORWARDED_FOR": "203.0.113.9"}, "203.0.113.9"),
        ({"REMOTE_ADDR": "10.0.0.2", "HTTP_X_FORWARDED_FOR": "not-an-ip"}, None),
        ({}, None),
    ],
)
def test_client_ip_trusts_only_the_proxy_appended_hop(meta, expected):
    assert audit.client_ip(meta) == expected


@override_settings(TRUSTED_PROXY_COUNT=0)
def test_client_ip_without_proxies_ignores_the_header():
    assert (
        audit.client_ip({"REMOTE_ADDR": "10.0.0.2", "HTTP_X_FORWARDED_FOR": "6.6.6.6"})
        == "10.0.0.2"
    )


# ---------------------------------------------------------------- failure policy (ADR-014)


def test_failed_write_is_raised_when_configured(monkeypatch):
    monkeypatch.setattr(
        AuditLog.objects, "create", lambda **k: (_ for _ in ()).throw(RuntimeError("db"))
    )
    with pytest.raises(RuntimeError):
        rec()


@override_settings(AUDIT_RAISE_ON_FAILURE=False)
def test_failed_write_is_logged_and_swallowed_in_production_mode(monkeypatch, caplog):
    monkeypatch.setattr(
        AuditLog.objects, "create", lambda **k: (_ for _ in ()).throw(RuntimeError("db"))
    )
    with caplog.at_level(logging.ERROR, logger="apps.core.audit"):
        assert rec(entity="x.y", entity_id="9") is None
    assert "audit write failed" in caplog.text and "x.y#9" in caplog.text


@override_settings(AUDIT_RAISE_ON_FAILURE=False)
def test_a_failed_write_does_not_poison_the_callers_transaction():
    # an invalid action fails inside the savepoint; the surrounding transaction stays usable
    assert audit.record(actor=None, action="NOT_AN_ACTION", entity="x", entity_id="1") is None
    assert User.objects.count() == 0


# ---------------------------------------------------------------- append-only


def test_rows_cannot_be_changed_or_deleted():
    row = rec()
    row.action = AuditAction.DELETE
    with pytest.raises(AppendOnlyError):
        row.save()
    with pytest.raises(AppendOnlyError):
        row.delete()
    with pytest.raises(AppendOnlyError):
        AuditLog.objects.all().update(entity="hacked")
    with pytest.raises(AppendOnlyError):
        AuditLog.objects.all().delete()
    with pytest.raises(AppendOnlyError):
        AuditLog.objects.bulk_update([row], ["entity"])
    row.refresh_from_db()
    assert row.action == AuditAction.CREATE


# ---------------------------------------------------------------- API


def api(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


def test_list_is_staff_only(staff, citizen):
    assert api().get("/api/v1/core/audit-logs/").status_code == 401
    assert api(citizen).get("/api/v1/core/audit-logs/").status_code == 403
    assert api(staff).get("/api/v1/core/audit-logs/").status_code == 200


def test_list_is_newest_first_paginated_and_hides_snapshots(staff):
    base = datetime.datetime(2026, 11, 1, 10, 0, tzinfo=datetime.UTC)
    for i in range(3):
        AuditLog.objects.create(
            at=base + datetime.timedelta(hours=i),
            actor_user=staff,
            actor_type="USER",
            action="CREATE",
            entity="e",
            entity_id=str(i),
            after={"k": i},
        )
    body = api(staff).get("/api/v1/core/audit-logs/?page_size=2").json()
    assert body["count"] == 3 and len(body["results"]) == 2 and body["next"]
    assert [r["entity_id"] for r in body["results"]] == ["2", "1"]
    first = body["results"][0]
    assert first["actor"] == {"id": str(staff.pk), "email": "staff@dscc.local"}
    assert "after" not in first and "before" not in first  # only the detail endpoint returns them
    assert (
        api(staff).get("/api/v1/core/audit-logs/?page_size=500").json()["count"] == 3
    )  # capped, not an error


def test_filters(staff, citizen):
    day1, day2 = (datetime.datetime(2026, 11, d, 12, 0, tzinfo=datetime.UTC) for d in (1, 5))
    AuditLog.objects.create(
        at=day1,
        actor_user=staff,
        actor_type="USER",
        action="CREATE",
        entity="core.file",
        entity_id="a",
    )
    AuditLog.objects.create(
        at=day2,
        actor_user=citizen,
        actor_type="CITIZEN",
        action="SUBMIT",
        entity="workflow.application",
        entity_id="b",
    )
    AuditLog.objects.create(
        at=day2,
        actor_user=None,
        actor_type="SYSTEM",
        action="ISSUE",
        entity="fleet.registration",
        entity_id="c",
    )
    client = api(staff)

    def ids(query: str) -> list[str]:
        return sorted(
            r["entity_id"]
            for r in client.get(f"/api/v1/core/audit-logs/?{query}").json()["results"]
        )

    assert ids("entity=core.file") == ["a"]
    assert ids("entity_id=b") == ["b"]
    assert ids("action=ISSUE") == ["c"]
    assert ids("actor=citizen@") == ["b"]  # part of the email
    assert ids(f"actor={staff.pk}") == ["a"]  # or the exact user id
    assert ids("actor=nobody") == []
    assert ids("date_from=2026-11-05") == ["b", "c"]
    assert ids("date_to=2026-11-04") == ["a"]
    assert ids("date_from=2026-11-02&date_to=2026-11-04") == []
    assert client.get("/api/v1/core/audit-logs/?action=NOPE").status_code == 400


def test_detail_returns_before_and_after(staff):
    row = rec(actor=staff, before={"a": 1}, after={"a": 2, "nid": "1234567890", "token": "t"})
    body = api(staff).get(f"/api/v1/core/audit-logs/{row.pk}/").json()
    assert body["before"] == {"a": 1}
    assert body["after"] == {"a": 2, "nid": "1234567890", "token": "<redacted>"}
    assert "user_agent" in body
    assert api(staff).get("/api/v1/core/audit-logs/999999/").status_code == 404
    assert api().get(f"/api/v1/core/audit-logs/{row.pk}/").status_code == 401


def test_file_upload_writes_an_audit_row_without_the_file_name(staff, monkeypatch):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.core import storage

    class Fake:
        def put_object(self, **k): ...

    monkeypatch.setattr(storage, "internal_client", lambda: Fake())
    client = api(staff)
    resp = client.post(
        "/api/v1/core/files/",
        {
            "file": SimpleUploadedFile("NID-1234567890-rahim.pdf", b"%PDF-1.7\n" + b"x" * 400),
            "purpose": "PERSON_DOC",
        },
        format="multipart",
        HTTP_X_REQUEST_ID="rid-upload",
    )
    assert resp.status_code == 201
    row = AuditLog.objects.get(entity="core.file")
    assert row.action == "CREATE" and row.actor_user == staff and row.entity_id == resp.json()["id"]
    assert row.after is not None
    assert row.after["sha256"] == resp.json()["sha256"] and row.after["purpose"] == "PERSON_DOC"
    assert row.request_id == "rid-upload"
    assert "NID-1234567890" not in str(row.after)  # personal data never reaches the audit log


def test_an_already_sealed_text_blob_is_kept_sealed(staff):
    sealed = pii.seal_nid("1987654321098")
    row = rec(actor=staff, after={"nid_encrypted": sealed})
    assert row.after == {"nid_sealed": sealed}
    body = api(staff).get(f"/api/v1/core/audit-logs/{row.pk}/").json()
    assert body["after"] == {"nid": "1987654321098"}
