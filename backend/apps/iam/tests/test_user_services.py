import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.iam.exceptions import ServiceUnavailable
from apps.iam.models import Office, Role, User, UserRole
from apps.iam.selectors import effective_access
from apps.iam.services import users as svc
from apps.iam.services._common import AssignmentInput, generate_temporary_password

pytestmark = pytest.mark.django_db


def _zone(code):
    from apps.geo.models import OpZone

    return OpZone.objects.create(
        code=code,
        area_code_bn="ক" if code == "Z1" else "খ",
        area_code_en=code,
        name_bn="অ",
        name_en="Z",
        colour_name_bn="ক",
        colour_name_en="x",
        colour_hex="#1F6FD1",
    )


def role_id(code):
    return Role.objects.get(code=code).pk


def create(actor, **kw):
    kw.setdefault("email", "New.Clerk@Example.com")
    kw.setdefault("full_name_bn", "নতুন কেরানি")
    return svc.create_staff_user(actor=actor, **kw)


def test_generated_passwords_meet_the_realm_policy():
    for _ in range(50):
        p = generate_temporary_password()
        assert len(p) >= 12 and any(c.isupper() for c in p)
        assert any(c.islower() for c in p) and any(c.isdigit() for c in p)


def test_create_with_temporary_password(make_actor, kc):
    actor = make_actor("dscc_admin")
    hq = Office.objects.get(code="HQ")
    result = create(
        actor,
        posting_office_id=hq.pk,
        roles=[AssignmentInput(role_id("data_entry_operator"), "OFFICE", [hq.pk])],
    )
    user = result.user
    assert result.temporary_password and len(result.temporary_password) == 16
    assert user.email == "new.clerk@example.com" and user.keycloak_sub == "kc-1"
    assert user.posting_office == hq and not user.has_usable_password()
    _, _, kw = kc.call("create_user")
    assert kw["temporary_password"] == result.temporary_password
    assert kw["required_actions"] == ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]
    assert kw["email_verified"] is True
    assigned = user.role_assignments.get()
    assert assigned.scope_type == "OFFICE" and assigned.granted_by == actor
    assert "page.applications" in effective_access(user).permissions
    row = AuditLog.objects.get(entity="iam.user", entity_id=str(user.pk))
    assert row.after is not None
    assert row.action == "CREATE" and row.after["roles"][0]["role"] == "data_entry_operator"


def test_the_password_never_reaches_the_audit_log(make_actor, kc):
    result = create(make_actor("dscc_admin"))
    text = " ".join(str(r.after) + str(r.before) for r in AuditLog.objects.all())
    assert result.temporary_password not in text


def test_create_with_email_link_sends_the_setup_mail(make_actor, kc):
    result = create(make_actor("dscc_admin"), password_mode="email_link")
    assert result.temporary_password is None
    assert "execute_actions_email" in kc.names()
    assert kc.call("create_user")[2]["temporary_password"] is None


def test_typed_password_must_follow_the_policy(make_actor, kc):
    actor = make_actor("dscc_admin")
    with pytest.raises(BusinessRuleError) as e:
        create(actor, temporary_password="short")
    assert e.value.code == "PASSWORD_POLICY"
    assert "create_user" not in kc.names()
    ok = create(actor, temporary_password="Str0ng-Passw0rd!")
    assert ok.temporary_password == "Str0ng-Passw0rd!"


def test_duplicate_email_is_a_conflict(make_actor, kc):
    actor = make_actor("dscc_admin")
    create(actor)
    with pytest.raises(ConflictError) as e:
        create(actor, email="new.clerk@example.com")
    assert e.value.code == "USER_EMAIL_EXISTS"
    kc.existing["other@example.com"] = {"id": "x"}  # exists only in Keycloak
    with pytest.raises(ConflictError):
        create(actor, email="other@example.com")


def test_keycloak_failure_creates_nothing(make_actor, kc):
    kc.fail.add("create_user")
    with pytest.raises(ServiceUnavailable):
        create(make_actor("dscc_admin"))
    assert not User.objects.filter(email="new.clerk@example.com").exists()


def test_django_failure_removes_the_keycloak_user(make_actor, kc, monkeypatch):
    from apps.core import audit

    def boom(**kw):
        raise RuntimeError("db down")

    monkeypatch.setattr(audit, "record", boom)
    with pytest.raises(RuntimeError):
        create(make_actor("dscc_admin"))
    assert kc.call("delete_user")[1] == ("kc-1",)
    assert not User.objects.filter(email="new.clerk@example.com").exists()


def test_mail_failure_removes_the_keycloak_user(make_actor, kc):
    kc.fail.add("execute_actions_email")
    with pytest.raises(ServiceUnavailable):
        create(make_actor("dscc_admin"), password_mode="email_link")
    assert "delete_user" in kc.names()
    assert not User.objects.filter(email="new.clerk@example.com").exists()


@pytest.mark.parametrize("bad", [("ALL", [uuid.uuid4()]), ("OP_ZONE", []), ("NOPE", [])])
def test_invalid_scopes_are_refused_before_keycloak(make_actor, kc, bad):
    with pytest.raises(BusinessRuleError) as e:
        create(
            make_actor("dscc_admin"), roles=[AssignmentInput(role_id("data_entry_operator"), *bad)]
        )
    assert e.value.code == "SCOPE_INVALID" and kc.calls == []


def test_inactive_or_unknown_role_is_refused(make_actor, kc):
    actor = make_actor("dscc_admin")
    with pytest.raises(BusinessRuleError) as e:
        create(actor, roles=[AssignmentInput(uuid.uuid4())])
    assert e.value.code == "ROLE_NOT_FOUND"


def test_only_a_super_admin_can_grant_super_admin(make_actor, kc):
    with pytest.raises(ConflictError) as e:
        create(make_actor("dscc_admin"), roles=[AssignmentInput(role_id("super_admin"))])
    assert e.value.code == "SUPER_ADMIN_ONLY"
    ok = create(make_actor("super_admin"), roles=[AssignmentInput(role_id("super_admin"))])
    assert ok.user.role_assignments.get().role.code == "super_admin"


def test_update_user_changes_profile_and_keycloak_name(make_actor, kc):
    actor = make_actor("dscc_admin")
    user = create(actor).user
    hq = Office.objects.get(code="HQ")
    svc.update_user(
        actor=actor, user=user, changes={"full_name_en": "New Clerk", "posting_office_id": hq.pk}
    )
    user.refresh_from_db()
    assert user.full_name_en == "New Clerk" and user.posting_office == hq
    assert kc.call("update_user")[2]["first_name"] == "New Clerk"
    row = AuditLog.objects.filter(entity="iam.user", action="UPDATE").latest("at")
    assert row.before is not None and row.after is not None
    assert row.before["full_name_en"] == "" and row.after["full_name_en"] == "New Clerk"
    with pytest.raises(BusinessRuleError):
        svc.update_user(actor=actor, user=user, changes={"email": "x@y.z"})


def test_disable_ends_sessions_and_blocks_the_user(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    svc.set_active(actor=admin, user=clerk, active=False, reason="left DSCC")
    clerk.refresh_from_db()
    assert clerk.is_active is False
    assert kc.names()[-2:] == ["set_enabled", "logout_user"]
    assert kc.call("set_enabled")[1][1] is False
    row = AuditLog.objects.filter(action="UPDATE", entity_id=str(clerk.pk)).latest("at")
    assert row.after is not None
    assert row.after["action"] == "disable" and row.after["reason"] == "left DSCC"
    svc.set_active(actor=admin, user=clerk, active=True)
    clerk.refresh_from_db()
    assert clerk.is_active is True and kc.calls[-1][0] == "set_enabled"


def test_disable_leaves_the_user_untouched_when_keycloak_fails(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    kc.fail.add("set_enabled")
    with pytest.raises(ServiceUnavailable):
        svc.set_active(actor=admin, user=clerk, active=False, reason="x")
    clerk.refresh_from_db()
    assert clerk.is_active is True


def test_cannot_disable_yourself(make_actor, kc):
    admin = make_actor("dscc_admin")
    make_actor("dscc_admin")
    with pytest.raises(ConflictError) as e:
        svc.set_active(actor=admin, user=admin, active=False, reason="x")
    assert e.value.code == "SELF_DISABLE"


def test_the_last_super_admin_cannot_be_disabled(make_actor, kc):
    only = make_actor("super_admin")
    admin = make_actor("dscc_admin")
    with pytest.raises(ConflictError) as e:
        svc.set_active(actor=admin, user=only, active=False, reason="x")
    assert e.value.code == "LAST_ADMIN" and kc.calls == []
    second = make_actor("super_admin")
    svc.set_active(actor=admin, user=only, active=False, reason="x")  # now another one remains
    assert second.is_active


def test_the_last_admin_role_holder_cannot_be_disabled(make_actor, kc):
    boss = make_actor("super_admin")
    only_admin = make_actor("dscc_admin")
    with pytest.raises(ConflictError):
        svc.set_active(actor=boss, user=only_admin, active=False, reason="x")


def test_reset_password_temporary_and_link(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    pw = svc.reset_password(actor=admin, user=clerk)
    assert pw and kc.call("reset_password")[1] == (clerk.keycloak_sub, pw)
    assert kc.call("reset_password")[2]["temporary"] is True
    assert svc.reset_password(actor=admin, user=clerk, mode="email_link") is None
    assert kc.call("execute_actions_email")[1][1] == ["UPDATE_PASSWORD"]
    rows = AuditLog.objects.filter(entity_id=str(clerk.pk), action="UPDATE")
    assert {(r.after or {})["mode"] for r in rows} == {"temporary", "email_link"}
    assert pw not in str([r.after for r in rows])
    with pytest.raises(BusinessRuleError):
        svc.reset_password(actor=admin, user=clerk, temporary_password="weak")


def test_resend_setup(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    svc.resend_setup(actor=admin, user=clerk)
    assert kc.call("execute_actions_email")[1][1] == ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]


def test_citizens_are_not_administered_here(make_actor, kc, django_user_model):
    citizen = django_user_model.objects.create_user("c@example.com", user_type="CITIZEN")
    with pytest.raises(BusinessRuleError) as e:
        svc.set_active(actor=make_actor("dscc_admin"), user=citizen, active=False, reason="x")
    assert e.value.code == "USER_NOT_STAFF"


# ---------------------------------------------------------------- assignments


def test_add_update_and_end_an_assignment_with_history(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    zone = _zone("Z1")
    a = svc.add_assignment(
        actor=admin, user=clerk, item=AssignmentInput(role_id("officer"), "OP_ZONE", [zone.pk])
    )
    assert "vehicle.manage" in effective_access(clerk).permissions
    zone = _zone("Z2").pk
    svc.update_assignment(actor=admin, assignment=a, changes={"scope_ids": [zone]})
    a.refresh_from_db()
    assert a.scope_ids == [zone]
    with pytest.raises(BusinessRuleError) as e:
        svc.update_assignment(actor=admin, assignment=a, changes={"scope_type": "ALL"})
    assert e.value.code == "SCOPE_INVALID"
    ended = svc.remove_assignment(actor=admin, assignment=a)
    assert UserRole.objects.filter(pk=a.pk).exists()  # history stays
    assert ended.valid_to == timezone.localdate() - timedelta(days=1)
    assert "page.garages" not in effective_access(clerk).permissions
    actions = list(
        AuditLog.objects.filter(entity="iam.user_role", entity_id=str(a.pk)).values_list(
            "action", flat=True
        )
    )
    assert actions == ["CONFIG_CHANGE"] * 3


def test_a_future_assignment_that_is_removed_never_takes_effect(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    future = timezone.localdate() + timedelta(days=10)
    a = svc.add_assignment(
        actor=admin, user=clerk, item=AssignmentInput(role_id("officer"), valid_from=future)
    )
    ended = svc.remove_assignment(actor=admin, assignment=a)
    assert ended.valid_to is not None
    assert ended.valid_from == ended.valid_to < timezone.localdate()


def test_period_must_not_end_before_it_starts(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    today = timezone.localdate()
    with pytest.raises(BusinessRuleError) as e:
        svc.add_assignment(
            actor=admin,
            user=clerk,
            item=AssignmentInput(
                role_id("officer"), valid_from=today, valid_to=today - timedelta(days=1)
            ),
        )
    assert e.value.code == "VALIDITY_INVALID"


def test_cannot_remove_your_own_management_role(make_actor, kc):
    admin = make_actor("dscc_admin")
    make_actor("dscc_admin")
    own = admin.role_assignments.get()
    with pytest.raises(ConflictError) as e:
        svc.remove_assignment(actor=admin, assignment=own)
    assert e.value.code == "SELF_LOCKOUT"
    assert effective_access(admin).has("user.manage")


def test_removing_the_last_admin_assignment_is_refused(make_actor, kc):
    boss = make_actor("super_admin")
    only = make_actor("dscc_admin")
    with pytest.raises(ConflictError) as e:
        svc.remove_assignment(actor=boss, assignment=only.role_assignments.get())
    assert e.value.code == "LAST_ADMIN"


def test_ending_an_admin_period_in_the_past_counts_as_removal(make_actor, kc):
    boss = make_actor("super_admin")
    only = make_actor("dscc_admin")
    with pytest.raises(ConflictError):
        svc.update_assignment(
            actor=boss,
            assignment=only.role_assignments.get(),
            changes={"valid_to": timezone.localdate() - timedelta(days=1)},
        )


def test_every_change_invalidates_the_cached_access(make_actor, kc):
    admin, clerk = make_actor("dscc_admin"), make_actor("data_entry_operator")
    assert not effective_access(clerk).has("page.garages")
    a = svc.add_assignment(actor=admin, user=clerk, item=AssignmentInput(role_id("officer")))
    assert effective_access(clerk).has("page.garages")
    svc.remove_assignment(actor=admin, assignment=a)
    assert not effective_access(clerk).has("page.garages")
