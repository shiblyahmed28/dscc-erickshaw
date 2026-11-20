import uuid

import pytest
from django.db import IntegrityError

from apps.iam.models import User

pytestmark = pytest.mark.django_db


def test_create_user_defaults_and_uuid_pk():
    user = User.objects.create_user("Officer@EXAMPLE.com", "pw-12345-test")
    assert isinstance(user.id, uuid.UUID)
    assert user.email == "Officer@example.com"  # domain lower-cased by normalize_email
    assert user.check_password("pw-12345-test")
    assert not user.is_staff and not user.is_superuser and user.is_active
    assert user.preferred_language == "BN" and user.preferred_theme == "DSCC"
    assert user.user_type == "STAFF"


def test_create_superuser():
    admin = User.objects.create_superuser("root@example.com", "pw-12345-test")
    assert admin.is_staff and admin.is_superuser


def test_superuser_flags_enforced():
    with pytest.raises(ValueError):
        User.objects.create_superuser("x@example.com", "pw", is_staff=False)


def test_email_required():
    with pytest.raises(ValueError):
        User.objects.create_user("", "pw")


def test_email_unique():
    User.objects.create_user("dup@example.com", "pw-12345-test")
    with pytest.raises(IntegrityError):
        User.objects.create_user("dup@example.com", "pw-12345-test")


def test_keycloak_sub_unique_but_nullable():
    User.objects.create_user("a@example.com", "pw-12345-test")
    User.objects.create_user("b@example.com", "pw-12345-test")  # two NULLs allowed
    User.objects.create_user("c@example.com", "pw-12345-test", keycloak_sub="sub-1")
    with pytest.raises(IntegrityError):
        User.objects.create_user("d@example.com", "pw-12345-test", keycloak_sub="sub-1")
