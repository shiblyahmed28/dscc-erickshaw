"""Shared builders for the licensing tests (X3.1). Sample people are invented (rule 20)."""

import itertools
from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.fleet import services as fleet_services
from apps.person.tests.factories import make_person

_n = itertools.count(1)


@pytest.fixture
def officer(django_user_model):
    return django_user_model.objects.create_user(
        "licence.officer@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def holder(officer):
    return make_person(officer, name_bn="সালমা খাতুন", name_en="SALMA KHATUN", mobile="01812345678")


@pytest.fixture
def maker(officer):
    """A manufacturer with its organisation and MANUFACTURER licence record (ADR-X31)."""
    n = next(_n)
    return fleet_services.create_manufacturer(
        actor=officer,
        code=f"LIC{n}",
        name_bn=f"নির্মাতা {n}",
        name_en=f"Maker {n}",
        licence_no=f"MFL-TYPED-{n}",
        licence_valid_to=timezone.localdate() + timedelta(days=300),
    )


@pytest.fixture
def company_licence(maker):
    from apps.licensing import selectors

    return selectors.manufacturer_licence(maker.organisation_id)


def issue(actor: Any, kind: str, **kw: Any):
    from apps.licensing import services

    return services.issue(actor=actor, kind=kind, **kw)
