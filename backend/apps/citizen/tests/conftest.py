import itertools
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.models import File
from apps.workflow.tests.factories import World

_n = itertools.count(1)


@pytest.fixture(autouse=True)
def _masters(db):
    """Rules (ages, SLA, NID limit), the fee table (the FORM fee) and the working calendar."""
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def make_citizen(django_user_model):
    def make(**over: Any):
        n = next(_n)
        return django_user_model.objects.create_user(
            f"citizen{n}@example.com",
            None,
            user_type="CITIZEN",
            full_name_bn="নাগরিক",
            full_name_en=f"Citizen {n}",
            **over,
        )

    return make


@pytest.fixture
def staff_user(django_user_model, grant):
    def make(*codes: str):
        n = next(_n)
        u = django_user_model.objects.create_user(
            f"off{n}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(u, *codes)
        return u

    return make


@pytest.fixture
def world(django_user_model):
    admin = django_user_model.objects.create_user(
        "adm@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    return World(admin)


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def my_file(user, purpose: str = "APPLICATION_DOC", mime: str = "application/pdf") -> File:
    n = next(_n)
    return File.objects.create(
        bucket="b",
        object_key=f"c/{n}.pdf",
        original_name="x.pdf" if mime == "application/pdf" else "x.png",
        mime_type=mime,
        size_bytes=1,
        sha256="0" * 64,
        purpose=purpose,
        uploaded_by=user,
    )
