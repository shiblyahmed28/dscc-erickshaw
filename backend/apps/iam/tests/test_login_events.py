import time
from datetime import UTC, datetime
from typing import Any

import pytest

from apps.iam import keycloak_admin, services
from apps.iam.enums import LoginResult
from apps.iam.models import LoginEvent, User

pytestmark = pytest.mark.django_db


def _ev(minutes_ago=1, etype="LOGIN", user_id="u-1", ip="10.0.0.5", error=None):
    ev = {
        "time": int((time.time() - minutes_ago * 60) * 1000),
        "type": etype,
        "userId": user_id,
        "clientId": "officer-portal",
        "ipAddress": ip,
        "details": {"username": "x"},
    }
    if error:
        ev["error"] = error
    return ev


@pytest.fixture
def kc_events(monkeypatch):
    state: dict[str, Any] = {"events": []}
    monkeypatch.setattr(keycloak_admin, "list_events", lambda **kw: list(state["events"]))
    return state


def test_events_are_mapped_and_linked_to_users(kc_events):
    user = User.objects.create_user("o@dscc.local", "pw-12345-test", keycloak_sub="u-1")
    kc_events["events"] = [
        _ev(1, "LOGIN"),
        _ev(2, "LOGIN_ERROR"),
        _ev(3, "LOGIN_ERROR", error="user_temporarily_disabled"),
        _ev(4, "USER_DISABLED_BY_TEMPORARY_LOCKOUT"),
        _ev(5, "LOGIN", user_id="unknown-sub"),
    ]
    assert services.sync_login_events() == 5
    by_result = {r: LoginEvent.objects.filter(result=r).count() for r in LoginResult.values}
    assert by_result == {"SUCCESS": 2, "FAILURE": 1, "LOCKED": 2, "MFA_FAILED": 0}
    ok = LoginEvent.objects.filter(result="SUCCESS", user=user).get()
    assert ok.ip == "10.0.0.5" and ok.source == "KEYCLOAK_EVENT"
    assert LoginEvent.objects.get(
        user__isnull=True
    ).kc_event_id  # unknown sub stored without a user


def test_sync_is_idempotent(kc_events):
    first, second = (
        _ev(1),
        _ev(2),
    )  # fixed timestamps: the same event must keep the same fingerprint
    kc_events["events"] = [first, second]
    assert services.sync_login_events() == 2
    assert services.sync_login_events() == 0
    kc_events["events"] = [first, second, _ev(0.5, user_id="u-2")]  # one genuinely new event
    assert services.sync_login_events() == 1
    assert LoginEvent.objects.count() == 3


def test_old_events_before_the_cursor_are_ignored(kc_events):
    services.sync_login_events()  # nothing yet
    LoginEvent.objects.create(at=datetime.now(UTC), result="SUCCESS", kc_event_id="seed")
    kc_events["events"] = [_ev(60 * 24 * 3)]  # three days old
    assert services.sync_login_events() == 0


def test_fingerprint_is_stable_and_distinguishes_events():
    a = _ev(1)
    assert services.event_fingerprint(a) == services.event_fingerprint(dict(a))
    assert services.event_fingerprint(a) != services.event_fingerprint(
        {**a, "ipAddress": "10.9.9.9"}
    )


def test_task_swallows_keycloak_outage(monkeypatch):
    from apps.iam.keycloak_admin import KeycloakAdminError
    from apps.iam.tasks import sync_login_events

    def down(**kw):
        raise KeycloakAdminError("down")

    monkeypatch.setattr(keycloak_admin, "list_events", down)
    assert sync_login_events.delay().get() == 0
