"""X10.1 (ADR-X82): the Reviewer (``verification_officer``) is merged into ``officer``.

Forward: ``officer`` gets every permission the reviewer role held (the union), keeps the higher of
the two ranks, and every reviewer assignment gets an ``officer`` assignment with the same scope and
validity; then the reviewer role is deactivated (never deleted: its assignments stay readable as
history). The default roles' descriptions follow the X10.1 table where nobody edited them.

What was added is written into one audit row (the ledger), so the reverse removes exactly that and
nothing an administrator added later: the copied assignments, the added permissions, the rank, and
the reviewer role's active flag. A database without the two roles (a fresh one, before
``seed_roles``) is left alone.
"""

from django.db import migrations

OLD, NEW = "verification_officer", "officer"
LEDGER_KEY = "x10_1_merge"

# (code, old bn, old en, new bn, new en): only a description nobody edited is replaced
DESCRIPTIONS = [
    (
        "super_admin",
        "ভেন্ডর/আইটি সুপারইউজার",
        "Vendor / IT superuser: every permission",
        "সুপার অ্যাডমিন: সব অনুমতি (ভেন্ডর/আইটি)",
        "Super admin: every permission (vendor / IT)",
    ),
    (
        "dscc_admin",
        "ডিএসসিসির সিস্টেম প্রশাসক",
        "DSCC system administrator",
        "অ্যাডমিন: ব্যবহারকারী, রোল, সেটিংস ও অডিট; সব পাতা দেখেন",
        "Admin: users, roles, settings and audit; sees every page",
    ),
    (
        "cro",
        "আবেদনের চূড়ান্ত সিদ্ধান্ত",
        "Final decision on applications",
        "অনুমোদনকারী: চূড়ান্ত অনুমোদন বা প্রত্যাখ্যান, এসকেলেশন, স্থগিত, আপিল",
        "Approver: final approval or rejection, escalation, suspension, appeals",
    ),
    (
        "police_countersigner",
        "ট্রাফিক বিভাগের প্রতিস্বাক্ষর",
        "Traffic Division countersignature",
        "ট্রাফিক প্রতিস্বাক্ষরকারী: ফিটনেস সনদে প্রতিস্বাক্ষর",
        "Traffic countersigner: countersigns fitness certificates",
    ),
    (
        "police_inspector",
        "ফিটনেস পরিদর্শন ও মাঠ স্ক্যান",
        "Fitness inspection and field scans",
        "পরিদর্শক: পরিদর্শন, মাঠ স্ক্যান ও লঙ্ঘন",
        "Inspector: inspections, field scans and violations",
    ),
    (
        "case_officer",
        "মামলা ও ব্যবস্থা গ্রহণ",
        "Cases and enforcement actions",
        "এনফোর্সমেন্ট কর্মকর্তা: মামলা ও ব্যবস্থা গ্রহণ",
        "Enforcement officer: cases and actions",
    ),
    (
        "finance_officer",
        "রাজস্ব ও মিলকরণ",
        "Revenue and reconciliation",
        "কর কর্মকর্তা: ইনভয়েস, বাতিল, মওকুফ, রাজস্ব প্রতিবেদন ও ফেরত",
        "Tax officer: invoices, cancellations, waivers, revenue reports and refunds",
    ),
    (
        "officer",
        "প্রক্রিয়াকরণ, প্রোফাইল ও নথি ইস্যু",
        "Processing, profiles and issuing documents",
        "নথি যাচাই, ফেরত ও ব্যাখ্যা চাওয়া, এনআইডি যাচাই; প্রোফাইল, গ্যারেজ, আবেদন ও নথি ইস্যু",
        "Verifies documents, returns or asks for clarification, checks NIDs; profiles, garages, "
        "applications and issuing documents",
    ),
    (
        "data_entry_operator",
        "কাউন্টারে তথ্য এন্ট্রি",
        "Counter data entry",
        "অপারেটর: কাউন্টারে আবেদন, ব্যক্তি তৈরি ও কাউন্টার পরিশোধ গ্রহণ",
        "Operator: counter applications, creating persons, counter payments",
    ),
    (
        "auditor",
        "শুধু পড়ার অধিকার নিয়ে তদারকি",
        "Read-only oversight",
        "নিরীক্ষক: সব জায়গায় শুধু পড়া, অডিট লগ",
        "Auditor: read-only everywhere, audit log",
    ),
]


def _bump() -> None:
    try:  # cached permission sets must not keep the old grants
        from apps.iam.access import bump_global_version

        bump_global_version()
    except Exception:  # noqa: BLE001 (no cache during a bare migrate is fine)
        pass


def _describe(apps, forward: bool) -> None:
    Role = apps.get_model("iam", "Role")
    for code, old_bn, old_en, new_bn, new_en in DESCRIPTIONS:
        src_bn, src_en, dst_bn, dst_en = (
            (old_bn, old_en, new_bn, new_en) if forward else (new_bn, new_en, old_bn, old_en)
        )
        Role.objects.filter(code=code, description_bn=src_bn).update(description_bn=dst_bn)
        Role.objects.filter(code=code, description_en=src_en).update(description_en=dst_en)


def merge(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    RolePermission = apps.get_model("iam", "RolePermission")
    UserRole = apps.get_model("iam", "UserRole")
    AuditLog = apps.get_model("core", "AuditLog")
    _describe(apps, forward=True)
    old = Role.objects.filter(code=OLD).first()
    new = Role.objects.filter(code=NEW).first()
    if old is None or new is None:
        _bump()
        return
    rows = AuditLog.objects.filter(entity="iam.role", entity_id=str(old.pk))
    merged = rows.filter(after__has_key=LEDGER_KEY).order_by("-id").first()
    undone = rows.filter(after__has_key="merge_undone").order_by("-id").first()
    if not old.is_active and merged and (undone is None or undone.id < merged.id):
        _bump()  # merged already: a second run must not overwrite the ledger the reverse needs
        return
    have = set(RolePermission.objects.filter(role=new).values_list("permission_id", flat=True))
    added: list[str] = []
    for rp in RolePermission.objects.filter(role=old).select_related("permission"):
        if rp.permission_id not in have:
            RolePermission.objects.create(role=new, permission_id=rp.permission_id)
            added.append(rp.permission.code)
    rank_before = new.rank
    if old.rank > new.rank:
        new.rank = old.rank
        new.save(update_fields=["rank"])
    created: list[str] = []
    for a in UserRole.objects.filter(role=old).order_by("created_at"):
        same = UserRole.objects.filter(
            user_id=a.user_id,
            role=new,
            scope_type=a.scope_type,
            scope_ids=a.scope_ids,
            valid_from=a.valid_from,
            valid_to=a.valid_to,
        )
        if same.exists():
            continue
        copy = UserRole.objects.create(
            user_id=a.user_id,
            role=new,
            scope_type=a.scope_type,
            scope_ids=list(a.scope_ids),
            valid_from=a.valid_from,
            valid_to=a.valid_to,
            granted_by_id=a.granted_by_id,
        )
        created.append(str(copy.pk))
    was_active = old.is_active
    old.is_active = False
    old.save(update_fields=["is_active"])
    AuditLog.objects.create(
        actor_type="SYSTEM",
        action="CONFIG_CHANGE",
        entity="iam.role",
        entity_id=str(old.pk),
        before={"code": OLD, "is_active": was_active},
        after={
            "code": OLD,
            "is_active": False,
            "merged_into": NEW,
            LEDGER_KEY: {
                "permissions_added": added,
                "assignments_created": created,
                "officer_rank_before": rank_before,
                "was_active": was_active,
            },
        },
    )
    _bump()


def unmerge(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    RolePermission = apps.get_model("iam", "RolePermission")
    UserRole = apps.get_model("iam", "UserRole")
    AuditLog = apps.get_model("core", "AuditLog")
    _describe(apps, forward=False)
    old = Role.objects.filter(code=OLD).first()
    new = Role.objects.filter(code=NEW).first()
    if old is None or new is None:
        _bump()
        return
    row = (
        AuditLog.objects.filter(entity="iam.role", entity_id=str(old.pk), after__has_key=LEDGER_KEY)
        .order_by("-id")
        .first()
    )
    if row is None:
        _bump()
        return
    ledger = row.after[LEDGER_KEY]
    # the copies are the migration's own rows; the workflow may have pointed a task at a user, never
    # at an assignment, so removing them loses nothing an officer did
    UserRole.objects.filter(pk__in=ledger["assignments_created"], role=new).delete()
    RolePermission.objects.filter(
        role=new, permission__code__in=ledger["permissions_added"]
    ).delete()
    new.rank = ledger["officer_rank_before"]
    new.save(update_fields=["rank"])
    old.is_active = ledger["was_active"]
    old.save(update_fields=["is_active"])
    AuditLog.objects.create(
        actor_type="SYSTEM",
        action="CONFIG_CHANGE",
        entity="iam.role",
        entity_id=str(old.pk),
        before={"code": OLD, "is_active": False},
        after={"code": OLD, "is_active": ledger["was_active"], "merge_undone": True},
    )
    _bump()


class Migration(migrations.Migration):
    dependencies = [
        ("iam", "0022_x101_role_default_scope"),
        ("core", "0007_audit_log"),
    ]
    operations = [migrations.RunPython(merge, unmerge)]
