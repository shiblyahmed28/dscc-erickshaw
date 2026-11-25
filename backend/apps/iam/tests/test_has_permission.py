import logging

import pytest
from rest_framework.test import APIClient

from apps.core.permissions import register_checker
from apps.iam.models import User

pytestmark = pytest.mark.django_db
AUDIT = "/api/v1/core/audit-logs/"
FILE_URL = "/api/v1/core/files/00000000-0000-0000-0000-000000000000/url/"


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def staff():
    return User.objects.create_user("s@dscc.local", "pw-12345-test", user_type="STAFF")


def test_a_mapped_code_is_required(staff, grant):
    assert client_for(staff).get(AUDIT).status_code == 403
    grant(staff, "page.audit")  # wrong code
    assert client_for(staff).get(AUDIT).status_code == 403
    grant(staff, "audit.view")
    assert client_for(staff).get(AUDIT).status_code == 200


def test_the_denial_uses_the_error_envelope(staff):
    body = client_for(staff).get(AUDIT).json()
    assert body["type"] == "permission" and body["code"] == "permission_denied"


def test_citizens_are_denied_even_when_they_hold_the_code(grant):
    citizen = User.objects.create_user("c@example.com", "pw-12345-test")
    grant(citizen, "audit.view")
    citizen.user_type = (
        "CITIZEN"  # W1.1: citizens cannot hold roles: turn a staff user into one in memory
    )
    assert client_for(citizen).get(AUDIT).status_code == 403


def test_anonymous_gets_401(api_client):
    assert api_client.get(AUDIT).status_code == 401


def test_no_checker_registered_denies_everyone(staff, grant):
    grant(staff, "audit.view")
    register_checker(None)
    try:
        assert client_for(staff).get(AUDIT).status_code == 403
    finally:
        from apps.iam.selectors import has_permission

        register_checker(has_permission)
    assert client_for(staff).get(AUDIT).status_code == 200


def test_a_view_without_a_declared_permission_is_denied_and_logged(staff, grant, caplog):
    from rest_framework.request import Request
    from rest_framework.test import APIRequestFactory
    from rest_framework.views import APIView

    from apps.core.permissions import HasPermission

    class Undeclared(APIView):
        pass

    grant(staff, "audit.view")
    raw = APIRequestFactory().get("/x")
    raw.user = staff
    request = Request(raw)
    request.user = staff
    with caplog.at_level(logging.WARNING, logger="apps.core.permissions"):
        assert HasPermission().has_permission(request, Undeclared()) is False
    assert "No permission declared for Undeclared" in caplog.text


def test_file_download_by_permission_or_uploader(staff, grant):
    from apps.core import files  # noqa: F401  (imported for the module's side of the rule)
    from apps.core.models import File

    record = File.objects.create(
        bucket="b",
        object_key="k/1.pdf",
        original_name="a.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
    )
    from apps.core.files import can_access

    assert can_access(staff, record) is False
    grant(staff, "page.audit")
    assert can_access(staff, record) is True
    record.uploaded_by = staff
    other = User.objects.create_user("x@dscc.local", "pw-12345-test", user_type="STAFF")
    assert can_access(other, record) is False
    record.uploaded_by = other
    assert can_access(other, record) is True


def test_a_map_value_may_list_several_codes_any_one_is_enough(staff, grant):
    from rest_framework.request import Request
    from rest_framework.test import APIRequestFactory
    from rest_framework.views import APIView

    from apps.core.permissions import HasPermission, permission_code_for

    class Either(APIView):
        permission_map = {"get": ("page.users", "page.roles")}

    raw = APIRequestFactory().get("/x")
    raw.user = staff
    request = Request(raw)
    request.user = staff
    assert permission_code_for(Either(), request) == "page.users"  # the first decides the scope
    assert HasPermission().has_permission(request, Either()) is False
    grant(staff, "page.roles")
    assert HasPermission().has_permission(request, Either()) is True
