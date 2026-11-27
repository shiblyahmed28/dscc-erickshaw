"""Enforcement test configuration."""

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def actor(django_user_model):
    return get_user_model().objects.create_user(
        "enf-actor@police.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en="Enforcement Actor",
    )
