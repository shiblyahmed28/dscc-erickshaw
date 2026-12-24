"""X10.1 review: nobody widens a zone scope, a super administrator's sign-in is theirs, and a
retired role code cannot be taken again."""

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import RoleKind, ScopeType
from apps.iam.models import UserRole
from apps.iam.services import roles as role_svc
from apps.iam.services import users as user_svc
from apps.iam.services._common import AssignmentInput

pytestmark = pytest.mark.django_db


@pytest.fixture
def zones():
    return make_zone(code="ZA", bn="চ", en="CA"), make_zone(code="ZB", bn="ছ", en="CB")


def limited_admin(make_actor, zone):
    """A DSCC admin whose own role covers one operating zone only."""
    admin = make_actor("dscc_admin")
    UserRole.objects.filter(user=admin).update(
        scope_type=ScopeType.OP_ZONE, scope_ids=[str(zone.pk)]
    )
    return admin


def test_a_zone_limited_admin_cannot_widen_their_own_scope(make_actor, zones):
    admin = limited_admin(make_actor, zones[0])
    own = UserRole.objects.get(user=admin)
    for changes in (
        {"scope_type": ScopeType.ALL, "scope_ids": []},
        {"scope_type": ScopeType.OP_ZONE, "scope_ids": [str(zones[1].pk)]},
    ):
        with pytest.raises(BusinessRuleError) as caught:
            user_svc.update_assignment(actor=admin, assignment=own, changes=changes)
        assert caught.value.code == "SCOPE_CEILING"


def test_a_zone_limited_admin_grants_only_inside_their_zone(make_actor, zones):
    admin = limited_admin(make_actor, zones[0])
    officer = make_actor("data_entry_operator")
    role = UserRole.objects.get(user=make_actor("officer")).role

    def grant(scope_type, scope_ids):
        item = AssignmentInput(role_id=role.pk, scope_type=scope_type, scope_ids=scope_ids)
        return user_svc.add_assignment(actor=admin, user=officer, item=item)

    with pytest.raises(BusinessRuleError) as caught:
        grant(ScopeType.ALL, [])
    assert caught.value.code == "SCOPE_CEILING"
    assert grant(ScopeType.OP_ZONE, [str(zones[0].pk)]).scope_ids == [str(zones[0].pk)]


def test_only_a_super_admin_changes_a_super_admin_account(make_actor, kc):
    admin = make_actor("dscc_admin")
    chief = make_actor("super_admin")
    held = UserRole.objects.get(user=chief)
    calls = (
        lambda: user_svc.reset_password(actor=admin, user=chief),
        lambda: user_svc.resend_setup(actor=admin, user=chief),
        lambda: user_svc.remove_assignment(actor=admin, assignment=held),
    )
    for call in calls:
        with pytest.raises(BusinessRuleError) as caught:
            call()
        assert caught.value.code == "SUPER_ADMIN_ACCOUNT"
    held.refresh_from_db()
    assert held.valid_to is None or held.valid_to >= timezone.localdate()


def test_the_retired_role_code_cannot_be_taken_again(make_actor):
    with pytest.raises(ConflictError) as caught:
        role_svc.create_role(
            actor=make_actor("super_admin"),
            code="verification_officer",
            name_bn="পুরনো",
            name_en="Old",
            organisation_kind=RoleKind.DSCC,
        )
    assert caught.value.code == "ROLE_RETIRED"
