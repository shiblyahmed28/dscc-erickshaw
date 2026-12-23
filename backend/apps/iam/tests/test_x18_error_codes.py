"""G-018: every refusal of the IAM services has a test that fails if the check is removed."""

import uuid

import pytest

from apps.core.tests.refusals import refused
from apps.iam.models import StaffProfile
from apps.iam.services import _common, organisations, profiles, roles, users
from apps.iam.services import offices as office_services

pytestmark = pytest.mark.django_db


@pytest.fixture
def root(make_actor, kc):
    return make_actor("super_admin")


def test_an_office_code_has_a_fixed_shape_and_is_used_once(root):
    data = {"code": "bad code", "name_bn": "ক", "name_en": "A"}
    refused("OFFICE_CODE_INVALID", office_services.create_office, actor=root, data=data)
    good = {**data, "code": "G018-OFF"}
    office_services.create_office(actor=root, data=dict(good))
    refused("OFFICE_CODE_EXISTS", office_services.create_office, actor=root, data=dict(good))


def test_an_unknown_office_is_refused(root):
    refused("OFFICE_NOT_FOUND", users._office, uuid.uuid4())


def test_an_unknown_organisation_is_refused(root):
    refused("ORGANISATION_NOT_FOUND", _common.staff_organisation, root, uuid.uuid4())


def test_an_organisation_code_has_a_fixed_shape_and_is_used_once(root):
    data = {"kind": "MANUFACTURER", "code": "no spaces!", "name_bn": "ক", "name_en": "A"}
    refused("ORG_CODE_INVALID", organisations.create_organisation, actor=root, data=data)
    good = {**data, "code": "G018-ORG"}
    organisations.create_organisation(actor=root, data=dict(good))
    refused("ORG_CODE_EXISTS", organisations.create_organisation, actor=root, data=dict(good))


def test_a_role_code_is_used_once(root):
    refused(
        "ROLE_CODE_EXISTS",
        roles.create_role,
        actor=root,
        code="data_entry_operator",
        name_bn="ক",
        name_en="A",
    )


def test_one_nid_belongs_to_one_staff_member(make_actor):
    first, second = make_actor("dscc_admin"), make_actor("data_entry_operator")
    nid = "1987654321098"
    profile, _ = StaffProfile.objects.get_or_create(user=first)
    profiles._set_nid(profile, nid)
    profile.save()
    other, _ = StaffProfile.objects.get_or_create(user=second)
    refused("STAFF_NID_EXISTS", profiles._set_nid, other, nid)


def test_a_password_cannot_be_reset_for_an_account_without_a_login(root, make_actor):
    user = make_actor("data_entry_operator")
    user.keycloak_sub = None
    user.save(update_fields=["keycloak_sub"])
    refused("USER_NOT_LINKED", users.reset_password, actor=root, user=user)
    refused("USER_NOT_LINKED", users.resend_setup, actor=root, user=user)
