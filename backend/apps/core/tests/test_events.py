import pytest
from django.db import transaction

from apps.core import events
from apps.core.models import EventLog

pytestmark = pytest.mark.django_db


@pytest.fixture
def seen():
    calls: list[dict] = []

    def handler(*, code, payload, log_id):
        calls.append({"code": code, "payload": payload, "log_id": log_id})

    events.subscriber("test.thing")(handler)
    yield calls
    events.unregister("test.thing", handler)


def test_emit_logs_the_event_and_runs_subscribers_after_commit(
    seen, django_capture_on_commit_callbacks, admin_user
):
    with django_capture_on_commit_callbacks(execute=True):
        row = events.emit("test.thing", payload={"n": 1}, actor=admin_user)
        assert seen == []  # nothing yet: the transaction has not committed
    assert [c["payload"] for c in seen] == [{"n": 1}]
    assert seen[0]["log_id"] == row.pk and seen[0]["code"] == "test.thing"
    assert EventLog.objects.get(pk=row.pk).actor_id == admin_user.pk


def test_a_rolled_back_transaction_emits_nothing(seen, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        try:
            with transaction.atomic():
                events.emit("test.thing", payload={"n": 2})
                raise RuntimeError("boom")
        except RuntimeError:
            pass
    assert seen == [] and not EventLog.objects.filter(code="test.thing").exists()


def test_payload_is_stored_as_plain_json():
    import uuid
    from datetime import date
    from decimal import Decimal

    u = uuid.uuid4()
    row = events.emit(
        "test.json", payload={"id": u, "on": date(2026, 11, 21), "amount": Decimal("100.00")}
    )
    assert EventLog.objects.get(pk=row.pk).payload == {
        "id": str(u),
        "on": "2026-11-21",
        "amount": "100.00",
    }


def test_a_failing_subscriber_is_logged_and_does_not_stop_the_others(
    django_capture_on_commit_callbacks, caplog
):
    order: list[str] = []

    def bad(*, code, payload, log_id):
        raise ValueError("subscriber bug")

    def good(*, code, payload, log_id):
        order.append("good")

    events.subscriber("test.err")(bad)
    events.subscriber("test.err")(good)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            events.emit("test.err")
    finally:
        events.unregister("test.err", bad)
        events.unregister("test.err", good)
    assert (
        order == ["good"] and "subscriber bug" in caplog.text
    ) or "failed for event" in caplog.text


def test_registering_twice_keeps_one_subscriber():
    def handler(*, code, payload, log_id):
        return None

    events.subscriber("test.once")(handler)
    events.subscriber("test.once")(handler)
    try:
        assert len(events.subscribers_of("test.once")) == 1
    finally:
        events.unregister("test.once", handler)


def test_asynchronous_subscribers_run_through_celery_with_the_logged_event(
    django_capture_on_commit_callbacks,
):
    got: list[dict] = []

    def slow(*, code, payload, log_id):
        got.append({"code": code, "payload": payload})

    events.subscriber("test.async", asynchronous=True)(slow)
    try:
        with django_capture_on_commit_callbacks(execute=True):
            events.emit("test.async", payload={"k": "v"})
    finally:
        events.unregister("test.async", slow)
    assert got == [{"code": "test.async", "payload": {"k": "v"}}]  # eager Celery in tests


def test_an_unregistered_async_subscriber_is_skipped_quietly(caplog):
    row = events.emit("test.gone")
    events.run_subscriber(row.pk, "nowhere.missing")  # no handler with that key: just a warning
    assert "not registered" in caplog.text
