import time

import pytest
from django.test import override_settings

from apps.iam.enums import UserType
from apps.iam.models import User

pytestmark = pytest.mark.django_db
ME = "/api/v1/iam/me/"


def _staff_user(email="someone@example.com", **kw):
    return User.objects.create_user(email, "pw-12345-test", **kw)


def test_valid_token_for_linked_staff_user(jwks, make_token, auth_client):
    user = _staff_user(keycloak_sub="sub-1")
    resp = auth_client(make_token(sub="sub-1")).get(ME)
    assert resp.status_code == 200
    assert resp.json()["id"] == str(user.id)
    assert resp.json()["user_type"] == "STAFF"


def test_citizen_token_autoprovisions_citizen(jwks, make_token, auth_client, monkeypatch):
    from apps.iam import keycloak_admin

    monkeypatch.setattr(keycloak_admin, "set_email_verified", lambda sub, v=True: None)
    token = make_token(
        azp="citizen-portal", sub="cit-1", email="Citizen@Example.com", email_verified=False
    )
    resp = auth_client(token).get(ME)
    assert resp.status_code == 200
    user = User.objects.get(keycloak_sub="cit-1")
    assert user.user_type == UserType.CITIZEN
    assert user.email == "citizen@example.com"
    assert not user.has_usable_password()


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": int(time.time()) - 600},  # expired
        {"nbf": int(time.time()) + 3600},  # not yet valid
        {"iss": "http://evil.example/realms/dscc"},  # wrong issuer
        {"aud": "some-other-api"},  # wrong audience
        {"azp": "unknown-client"},  # unknown azp
        {"aud": None},  # no audience at all
    ],
)
def test_invalid_claims_are_401(jwks, make_token, auth_client, overrides):
    _staff_user(keycloak_sub="sub-x")
    resp = auth_client(make_token(sub="sub-x", **overrides)).get(ME)
    assert resp.status_code == 401
    assert resp.json()["type"] == "permission"
    assert resp.json()["code"] == "authentication_failed"
    assert resp["WWW-Authenticate"].startswith("Bearer")


def test_bad_signature_is_401(jwks, make_token, auth_client):
    from apps.iam.tests.conftest import KeyPair

    other = KeyPair()  # same kid, different key
    claims_token = other.sign(
        {
            "iss": "http://localhost:8081/realms/dscc",
            "aud": "dscc-api",
            "sub": "s",
            "azp": "officer-portal",
            "exp": int(time.time()) + 300,
        }
    )
    assert auth_client(claims_token).get(ME).status_code == 401


def test_unknown_kid_refetches_jwks_once_then_succeeds(jwks, make_token, auth_client, keypair):
    _staff_user(keycloak_sub="sub-k")
    jwks["keys"] = []  # cache is warm but empty of the key
    client = auth_client(make_token(sub="sub-k"))
    jwks["keys"] = []
    assert client.get(ME).status_code == 401  # still unknown after refetch
    assert jwks["calls"] == 2  # initial fetch + exactly one forced refetch

    jwks["keys"] = [keypair.jwk()]  # key rotated in: the refetch finds it
    assert client.get(ME).status_code == 200


def test_jwks_is_cached_between_requests(jwks, make_token, auth_client):
    _staff_user(keycloak_sub="sub-c")
    client = auth_client(make_token(sub="sub-c"))
    client.get(ME)
    client.get(ME)
    assert jwks["calls"] == 1


def test_jwks_outage_is_401_not_500(monkeypatch, make_token, auth_client):
    import requests

    from apps.iam import keycloak_jwks

    def boom():
        raise requests.ConnectionError("down")

    monkeypatch.setattr(keycloak_jwks, "fetch_jwks", boom)
    assert auth_client(make_token()).get(ME).status_code == 401


def test_missing_or_malformed_header(jwks, auth_client):
    from rest_framework.test import APIClient

    assert APIClient().get(ME).status_code == 401
    assert auth_client("not.a.jwt").get(ME).status_code == 401
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer")
    assert client.get(ME).status_code == 401


def test_unknown_staff_sub_is_403_when_autoprovision_off(jwks, make_token, auth_client):
    resp = auth_client(make_token(sub="nobody")).get(ME)
    assert resp.status_code == 403
    assert resp.json()["code"] == "account_not_provisioned"
    assert resp.json()["message_bn"] and resp.json()["message_en"]
    assert not User.objects.filter(keycloak_sub="nobody").exists()


@override_settings(KEYCLOAK_AUTOPROVISION_STAFF=True)
def test_staff_autoprovision_when_dev_flag_on(jwks, make_token, auth_client):
    assert (
        auth_client(make_token(sub="dev-staff", email="dev@dscc.local")).get(ME).status_code == 200
    )
    assert User.objects.get(keycloak_sub="dev-staff").user_type == UserType.STAFF


def test_existing_email_is_linked_and_sub_saved(jwks, make_token, auth_client):
    pre = _staff_user("officer@dscc.local")
    resp = auth_client(make_token(sub="sub-new", email="Officer@dscc.local")).get(ME)
    assert resp.status_code == 200
    pre.refresh_from_db()
    assert pre.keycloak_sub == "sub-new"


def test_unverified_email_is_not_linked_for_staff(jwks, make_token, auth_client):
    pre = _staff_user("officer@dscc.local")
    resp = auth_client(
        make_token(sub="sub-new", email="officer@dscc.local", email_verified=False)
    ).get(ME)
    assert resp.status_code == 403  # would otherwise let anyone claim a pre-created account
    pre.refresh_from_db()
    assert pre.keycloak_sub is None


def test_precreated_citizen_is_linked_by_email_on_first_code_login(
    jwks, make_token, auth_client, monkeypatch
):
    from apps.iam import keycloak_admin

    calls = []
    monkeypatch.setattr(
        keycloak_admin, "set_email_verified", lambda sub, v=True: calls.append((sub, v))
    )
    pre = User.objects.create(email="cit@example.com", user_type=UserType.CITIZEN)
    resp = auth_client(
        make_token(
            azp="citizen-portal", sub="cit-sub", email="cit@example.com", email_verified=False
        )
    ).get(ME)
    assert resp.status_code == 200
    pre.refresh_from_db()
    assert pre.keycloak_sub == "cit-sub"
    assert calls == [
        ("cit-sub", True)
    ]  # mailbox proven by the code -> emailVerified set (eager celery)


def test_disabled_user_is_403(jwks, make_token, auth_client):
    _staff_user(keycloak_sub="sub-d", is_active=False)
    resp = auth_client(make_token(sub="sub-d")).get(ME)
    assert resp.status_code == 403
    assert resp.json()["code"] == "account_disabled"


def test_staff_user_with_citizen_client_token_is_rejected(jwks, make_token, auth_client):
    _staff_user(keycloak_sub="sub-s")  # a staff SSO session reused by the citizen client
    resp = auth_client(make_token(azp="citizen-portal", sub="sub-s")).get(ME)
    assert resp.status_code == 403
    assert resp.json()["code"] == "account_type_mismatch"


@pytest.mark.parametrize("settings_urls", ["apps.iam.tests.urls_test"])
def test_citizen_token_on_staff_only_view_is_403(
    jwks, make_token, auth_client, settings, settings_urls
):
    settings.ROOT_URLCONF = settings_urls
    User.objects.create(email="cit@example.com", user_type=UserType.CITIZEN, keycloak_sub="c1")
    staff = _staff_user("s@example.com", keycloak_sub="s1")
    assert staff.user_type == UserType.STAFF
    citizen_client = auth_client(
        make_token(azp="citizen-portal", sub="c1", email="cit@example.com")
    )
    assert citizen_client.get("/t/staff/").status_code == 403
    assert citizen_client.get("/t/citizen/").status_code == 200
    staff_client = auth_client(make_token(sub="s1", email="s@example.com"))
    assert staff_client.get("/t/staff/").status_code == 200
    assert staff_client.get("/t/citizen/").status_code == 403


# ---------------------------------------------------------------- auth events are audited


def _rows(**filters):
    from apps.core.models import AuditLog

    return list(AuditLog.objects.filter(entity="iam.user", **filters).order_by("id"))


def test_first_login_provisioning_is_audited(jwks, make_token, auth_client, monkeypatch):
    from apps.iam import keycloak_admin

    monkeypatch.setattr(keycloak_admin, "set_email_verified", lambda sub, v=True: None)
    auth_client(make_token(azp="citizen-portal", sub="cit-9", email="c9@example.com")).get(ME)
    user = User.objects.get(keycloak_sub="cit-9")
    (row,) = _rows(entity_id=str(user.pk))
    assert row.action == "CREATE" and row.actor_user == user
    assert row.after == {"action": "auto_provision", "user_type": "CITIZEN"}


def test_linking_an_account_by_email_is_audited(jwks, make_token, auth_client):
    user = _staff_user("link@example.com")
    auth_client(make_token(sub="sub-link", email="link@example.com")).get(ME)
    (row,) = _rows(entity_id=str(user.pk))
    assert row.action == "UPDATE" and row.after == {
        "action": "link_keycloak",
        "client": "officer-portal",
    }


def test_refused_sign_ins_are_audited_once_per_account_and_reason(jwks, make_token, auth_client):
    user = _staff_user(keycloak_sub="sub-off", is_active=False)
    client = auth_client(make_token(sub="sub-off"))
    for _ in range(3):
        assert client.get(ME).status_code == 403
    (row,) = _rows(entity_id=str(user.pk))
    assert row.action == "LOGIN" and row.after == {"result": "DENIED", "reason": "account_disabled"}


def test_unknown_staff_account_denial_is_audited_by_keycloak_id(jwks, make_token, auth_client):
    assert auth_client(make_token(sub="ghost-1")).get(ME).status_code == 403
    (row,) = _rows(entity_id="ghost-1")
    assert row.actor_user is None and row.after["reason"] == "account_not_provisioned"
    assert "someone@example.com" not in str(row.after) + row.entity_id  # no email in the log
