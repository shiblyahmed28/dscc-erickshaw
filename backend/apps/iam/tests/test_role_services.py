import pytest

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.iam.models import Role, UserRole
from apps.iam.selectors import effective_access
from apps.iam.services import roles as svc

pytestmark = pytest.mark.django_db


def codes(role):
    return set(svc.role_permission_codes(role))


def test_create_a_role_as_a_copy_with_changes(make_actor):
    admin = make_actor("dscc_admin")
    operator = Role.objects.get(code="data_entry_operator")
    role = svc.create_role(
        actor=admin,
        code="zone_clerk",
        name_bn="জোন কেরানি",
        name_en="Zone clerk",
        rank=12,
        copy_from_id=operator.pk,
    )
    assert role.is_system is False and role.rank == 12 and role.created_by == admin
    assert codes(role) == codes(operator)
    assert "page.approvals" not in codes(operator)  # added below
    diff = svc.set_role_permissions(
        actor=admin,
        role=role,
        codes=sorted((codes(role) - {"payment.record_counter"}) | {"page.approvals"}),
    )
    assert diff.added == ["page.approvals"] and diff.removed == ["payment.record_counter"]
    rows = AuditLog.objects.filter(entity="iam.role", entity_id=str(role.pk))
    assert [r.action for r in rows.order_by("at")] == ["CONFIG_CHANGE", "CONFIG_CHANGE"]
    last = rows.latest("at")
    assert last.before is not None and last.after is not None
    assert (
        "page.approvals" in last.after["permissions"]
        and "page.approvals" not in last.before["permissions"]
    )


@pytest.mark.parametrize("code", ["Bad Code", "ab", "1abc", "x" * 51])
def test_role_code_format(make_actor, code):
    with pytest.raises(BusinessRuleError) as e:
        svc.create_role(actor=make_actor("dscc_admin"), code=code, name_bn="ক", name_en="x")
    assert e.value.code == "ROLE_CODE_INVALID"


def test_duplicate_code_and_unknown_permission(make_actor):
    admin = make_actor("dscc_admin")
    with pytest.raises(ConflictError):
        svc.create_role(actor=admin, code="data_entry_operator", name_bn="ক", name_en="x")
    with pytest.raises(BusinessRuleError) as e:
        svc.create_role(
            actor=admin, code="clerk_x", name_bn="ক", name_en="x", permission_codes=["no.such"]
        )
    assert e.value.code == "PERMISSION_UNKNOWN" and e.value.data == {"codes": ["no.such"]}
    assert not Role.objects.filter(code="clerk_x").exists()


def test_system_roles_keep_their_code_and_cannot_be_deactivated_or_deleted(make_actor):
    admin = make_actor("dscc_admin")
    officer = Role.objects.get(code="officer")
    svc.update_role(actor=admin, role=officer, changes={"rank": 25, "name_en": "Officer II"})
    officer.refresh_from_db()
    assert officer.rank == 25 and officer.code == "officer" and officer.is_system
    with pytest.raises(ConflictError):
        svc.update_role(actor=admin, role=officer, changes={"is_active": False})
    with pytest.raises(BusinessRuleError):
        svc.update_role(actor=admin, role=officer, changes={"code": "x"})
    with pytest.raises(ConflictError) as e:
        svc.delete_role(actor=admin, role=officer)
    assert e.value.code == "SYSTEM_ROLE_LOCKED"


def test_super_admin_permissions_are_fixed(make_actor):
    with pytest.raises(ConflictError):
        svc.set_role_permissions(
            actor=make_actor("super_admin"), role=Role.objects.get(code="super_admin"), codes=[]
        )


def test_delete_only_unassigned_custom_roles(make_actor):
    admin = make_actor("dscc_admin")
    unused = svc.create_role(actor=admin, code="unused_role", name_bn="ক", name_en="x")
    svc.delete_role(actor=admin, role=unused)
    assert not Role.objects.filter(code="unused_role").exists()
    used = svc.create_role(actor=admin, code="used_role", name_bn="ক", name_en="x")
    UserRole.objects.create(user=make_actor("data_entry_operator"), role=used)
    with pytest.raises(ConflictError) as e:
        svc.delete_role(actor=admin, role=used)
    assert e.value.code == "ROLE_IN_USE"


def test_changing_role_permissions_applies_to_holders_immediately(make_actor):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    operator = Role.objects.get(code="data_entry_operator")
    assert effective_access(clerk).has("payment.record_counter")
    svc.set_role_permissions(
        actor=admin, role=operator, codes=sorted(codes(operator) - {"payment.record_counter"})
    )
    assert not effective_access(clerk).has("payment.record_counter")


def test_an_unchanged_permission_set_writes_no_audit_row(make_actor):
    admin = make_actor("dscc_admin")
    operator = Role.objects.get(code="data_entry_operator")
    before = AuditLog.objects.count()
    diff = svc.set_role_permissions(actor=admin, role=operator, codes=sorted(codes(operator)))
    assert diff.added == diff.removed == [] and AuditLog.objects.count() == before


def test_cannot_strip_your_own_management_permissions(make_actor):
    # X10.1: only the super admin edits the `dscc_admin` role, so the self-lockout guard is shown
    # on the police administrator editing their own role
    admin = make_actor("police_admin")
    make_actor("police_admin")
    role = Role.objects.get(code="police_admin")
    with pytest.raises(ConflictError) as e:
        svc.set_role_permissions(
            actor=admin, role=role, codes=sorted(codes(role) - {"role.manage"})
        )
    assert e.value.code == "SELF_LOCKOUT"
    assert "role.manage" in codes(role)  # rolled back
    with pytest.raises(ConflictError):
        svc.update_role(actor=admin, role=role, changes={"is_active": False})
