"""Shared builders for the licensing tests (X3.1). Sample people are invented (rule 20)."""

import itertools
from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.fleet import services as fleet_services
from apps.iam.models import Role, UserRole, organisation_of_kind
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


# ------------------------------------------------------------------ X3.4: committees


@pytest.fixture
def rbac_admin(admin_user):
    """A super administrator, with the permissions, default roles and rules seeded."""
    for command in ("seed_permissions", "seed_roles", "seed_rules"):
        call_command(command, verbosity=0)
    return admin_user


@pytest.fixture
def person_of(django_user_model, rbac_admin):
    """A user of an organisation of ``org`` kind holding ``role``."""

    def make(name: str, role: str = "committee_member", org: str = "COMMITTEE"):
        user = django_user_model.objects.create_user(
            f"{name}@committee.local",
            "pw-12345-test",
            user_type="STAFF",
            organisation=organisation_of_kind(org),
            full_name_bn=f"সদস্য {name}",
            full_name_en=name,
        )
        UserRole.objects.create(user=user, role=Role.objects.get(code=role))
        return user

    return make


@pytest.fixture
def trio(rbac_admin, person_of):
    """An active model committee: chair, member-secretary and one member."""
    from apps.licensing import committees

    committee = committees.save_committee(
        actor=rbac_admin, name_bn="মডেল কমিটি", name_en="Model committee", purpose="MODEL"
    )
    users = {
        "CHAIR": person_of("chair", "committee_chair"),
        "SECRETARY": person_of("secretary"),
        "MEMBER": person_of("member", org="DSCC"),
    }
    for role, user in users.items():
        committees.add_member(actor=rbac_admin, committee=committee, user_id=user.pk, role=role)
    return committee, users["CHAIR"], users["SECRETARY"], users["MEMBER"]
