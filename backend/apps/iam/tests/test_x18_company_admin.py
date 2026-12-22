"""X18 (decided 2026-12-22): creating a manufacturer can also create its first administrator,
who sets the password from a link sent to the company e-mail."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.fleet import services
from apps.iam.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(django_user_model, grant, rbac):
    user = django_user_model.objects.create_user(
        "mfr-admin18@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "settings.fleet_masters_manage", "page.settings")
    return user


def body(**over):
    data = {
        "code": "ZETA", "name_bn": "জ", "name_en": "Zeta Motors", "licence_no": "L-18",
        "licence_valid_to": str(timezone.localdate() + timedelta(days=60)), "seats": [2],
        "email": "office@zeta-motors.example", "contact_person": "Rahim Uddin",
        "create_admin": True,
    }  # fmt: skip
    data.update(over)
    return data


def test_the_company_gets_its_first_administrator_with_a_link_and_no_password(admin, kc):
    c = APIClient()
    c.force_authenticate(admin)
    made = c.post("/api/v1/fleet/manufacturers/", body(), format="json")
    assert made.status_code == 201, made.content
    user = User.objects.get(email="office@zeta-motors.example")
    assert user.organisation is not None and user.organisation.kind == "MANUFACTURER"
    assert user.role_assignments.get().role.code == "manufacturer_admin"
    assert "execute_actions_email" in kc.names()  # the set-password link went out
    assert kc.call("create_user")[2]["temporary_password"] is None
    assert "password" not in made.content.decode().lower().replace("set-password", "")


def test_no_administrator_is_made_unless_asked(admin, kc):
    c = APIClient()
    c.force_authenticate(admin)
    assert (
        c.post("/api/v1/fleet/manufacturers/", body(create_admin=False), format="json").status_code
        == 201
    )
    assert not User.objects.filter(email="office@zeta-motors.example").exists()
    assert "create_user" not in kc.names()


def test_an_administrator_needs_the_company_email(admin, kc):
    with pytest.raises(BusinessRuleError) as e:
        services.create_manufacturer(
            actor=admin,
            name_bn="জ",
            name_en="Zeta",
            code="ZETA",
            licence_no="L-18",
            licence_valid_to=timezone.localdate() + timedelta(days=60),
            create_admin=True,
        )
    assert e.value.code == "MANUFACTURER_ADMIN_EMAIL_REQUIRED"
    from apps.fleet.models import Manufacturer

    assert not Manufacturer.objects.filter(code="ZETA").exists()  # nothing half-made


def test_an_email_already_in_use_refuses_the_whole_creation(admin, kc, django_user_model):
    django_user_model.objects.create_user("office@zeta-motors.example", "pw-12345-test")
    c = APIClient()
    c.force_authenticate(admin)
    r = c.post("/api/v1/fleet/manufacturers/", body(), format="json")
    assert r.status_code == 409
    from apps.fleet.models import Manufacturer

    assert not Manufacturer.objects.filter(code="ZETA").exists()
