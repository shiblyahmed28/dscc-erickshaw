"""X18 W01 and W24: a user disabled by an administrator is refused at once, with a token that was
already in use; every administrator action on a user leaves an audit row."""

import pytest
from rest_framework.test import APIClient

from apps.core.models import AuditLog
from apps.iam.models import User
from apps.iam.tests.conftest import rbac  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
U = "/api/v1/iam/users/"
ME = "/api/v1/iam/me/"


@pytest.fixture
def admin(make_actor, kc):
    return make_actor("dscc_admin")


def test_a_token_in_use_stops_working_the_moment_the_user_is_disabled(
    jwks,
    make_token,
    auth_client,
    admin,
    kc,
):
    clerk = User.objects.create_user(
        "w01.clerk@example.com", "pw-12345-test", keycloak_sub="sub-w01"
    )
    token = make_token(sub="sub-w01")
    assert auth_client(token).get(ME).status_code == 200
    boss = APIClient()
    boss.force_authenticate(admin)
    assert (
        boss.post(f"{U}{clerk.pk}/disable/", {"reason": "left"}, format="json").status_code == 200
    )
    refused = auth_client(token).get(ME)
    assert refused.status_code == 403 and refused.json()["code"] == "account_disabled"
    assert boss.post(f"{U}{clerk.pk}/enable/", {}, format="json").status_code == 200
    assert auth_client(token).get(ME).status_code == 200


def test_each_administrator_action_on_a_user_leaves_an_audit_row(admin, make_actor, kc):
    clerk = make_actor("data_entry_operator")
    c = APIClient()
    c.force_authenticate(admin)

    def rows() -> int:
        return AuditLog.objects.filter(entity_id=str(clerk.pk)).count()

    steps = [
        ("patch", f"{U}{clerk.pk}/", {"job_role": "Clerk"}),
        ("post", f"{U}{clerk.pk}/disable/", {"reason": "left"}),
        ("post", f"{U}{clerk.pk}/enable/", {}),
        ("post", f"{U}{clerk.pk}/reset-password/", {}),
    ]
    for method, url, body in steps:
        before = rows()
        assert getattr(c, method)(url, body, format="json").status_code == 200, url
        assert rows() > before, f"{method} {url} left no audit row"


def test_a_temporary_password_is_never_written_to_the_audit_log(admin, make_actor, kc):
    clerk = make_actor("data_entry_operator")
    c = APIClient()
    c.force_authenticate(admin)
    secret = c.post(f"{U}{clerk.pk}/reset-password/", {}, format="json").json()[
        "temporary_password"
    ]
    assert secret
    assert not any(secret in str(r.before) + str(r.after) for r in AuditLog.objects.all())
