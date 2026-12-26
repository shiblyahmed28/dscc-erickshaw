"""M0.3: the mobile app's two sign-in clients, ``/mobile/health/`` and ``/mobile/me/``."""

import os
import subprocess
import sys

import pytest
from django.conf import settings
from django.test import override_settings

from apps.iam.models import User

pytestmark = pytest.mark.django_db

HEALTH = "/api/v1/mobile/health/"
ME = "/api/v1/mobile/me/"
CITIZEN_ME = "/api/v1/citizen/me/"
OFFICER_APP = "officer-mobile"
CITIZEN_APP = "citizen-mobile"
OTHER_ISSUER = "http://192.168.1.5:8081/realms/dscc"


@pytest.fixture
def signed_in(jwks, make_token, auth_client):
    def client_for(user: User, azp: str, **claims):
        token = make_token(azp=azp, sub=user.keycloak_sub, email=user.email, **claims)
        return auth_client(token)

    return client_for


@pytest.fixture
def citizen(db):
    return User.objects.create_user(
        "citizen@example.com",
        "pw-12345-test",
        user_type="CITIZEN",
        keycloak_sub="citizen-1",
        full_name_bn="মোঃ আব্দুল করিম",
        full_name_en="Md. Abdul Karim",
    )


def test_health_needs_no_sign_in(api_client):
    response = api_client.get(HEALTH)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "dscc-mobile"}


def test_me_needs_a_sign_in(api_client):
    assert api_client.get(ME).status_code == 401


def test_me_of_an_officer_who_may_file_cases(make_actor, signed_in):
    officer = make_actor(
        "police_inspector",
        full_name_bn="মোঃ রফিকুল ইসলাম",
        full_name_en="Md. Rafiqul Islam",
        designation_bn="সার্জেন্ট",
        designation_en="Sergeant",
    )

    body = signed_in(officer, OFFICER_APP).get(ME).json()

    assert body["user_type"] == "STAFF"
    assert body["id"] == str(officer.pk)
    assert body["name_bn"] == "মোঃ রফিকুল ইসলাম"
    assert body["designation_en"] == "Sergeant"
    assert body["organisation"]["kind"] == "POLICE"
    assert [r["code"] for r in body["roles"]] == ["police_inspector"]
    assert set(body["roles"][0]) == {"code", "name_bn", "name_en"}
    assert body["flags"]["can_scan"] is True
    assert body["flags"]["can_file_case"] is True


def test_me_of_an_officer_without_case_permission(make_actor, signed_in):
    officer = make_actor("finance_officer")

    flags = signed_in(officer, OFFICER_APP).get(ME).json()["flags"]

    assert flags["can_file_case"] is False
    assert flags["can_scan"] is False


def test_me_of_a_citizen_has_no_flags(citizen, signed_in):
    body = signed_in(citizen, CITIZEN_APP).get(ME).json()

    assert body["user_type"] == "CITIZEN"
    assert body["name_en"] == "Md. Abdul Karim"
    assert body["flags"] == {
        "can_scan": False,
        "can_file_case": False,
        "can_search": False,
        "can_view_tasks": False,
    }


def test_a_staff_account_in_the_citizen_app_is_refused(make_actor, signed_in):
    response = signed_in(make_actor("finance_officer"), CITIZEN_APP).get(ME)

    assert response.status_code == 403
    assert response.json()["code"] == "WRONG_APP_ROLE"
    assert response.json()["message_bn"]


def test_even_the_super_admin_is_refused_in_the_citizen_app(make_actor, signed_in):
    response = signed_in(make_actor("super_admin"), CITIZEN_APP).get(CITIZEN_ME)

    assert response.status_code == 403
    assert response.json()["code"] == "WRONG_APP_ROLE"


def test_a_citizen_account_in_the_officer_app_is_refused(citizen, signed_in):
    response = signed_in(citizen, OFFICER_APP).get(ME)

    assert response.status_code == 403
    assert response.json()["code"] == "WRONG_APP_ROLE"


def test_citizen_endpoints_accept_the_citizen_app(citizen, signed_in):
    app = signed_in(citizen, CITIZEN_APP).get(CITIZEN_ME)
    portal = signed_in(citizen, "citizen-portal").get(CITIZEN_ME)

    assert app.status_code == 200
    assert app.json() == portal.json()


def test_another_issuer_is_refused_unless_listed(citizen, signed_in):
    client = signed_in(citizen, CITIZEN_APP, iss=OTHER_ISSUER)

    assert client.get(ME).status_code == 401
    with override_settings(KEYCLOAK_EXTRA_ISSUERS=[OTHER_ISSUER]):
        assert client.get(ME).status_code == 200


def test_production_settings_refuse_extra_issuers():
    """In its own process: importing the production settings must stop with this reason."""
    result = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=settings.BASE_DIR,
        env={
            **os.environ,
            "KEYCLOAK_EXTRA_ISSUERS": OTHER_ISSUER,
            "TAG_ALLOW_SIMULATOR": "true",  # the simulator guard (X13.1) comes first in prod.py
            "PII_ENCRYPTION_KEY": "test-only",
            "PII_HASH_PEPPER": "test-only",
            "RIDE_JWT_SIGNING_KEY": "test-only-0123456789-0123456789-0123",
        },
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "ImproperlyConfigured: KEYCLOAK_EXTRA_ISSUERS" in result.stderr
