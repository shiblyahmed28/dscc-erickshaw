"""W1.1 (2/3): organisations, users into organisations, Revision R roles renamed to the W roles.

Demo data only: the reverse puts the old role codes back but does not restore which users were
moved to the Police organisation or which police assignments were ended on mixed accounts.
"""

from django.db import migrations

# old code -> (new code, kind, name_bn, name_en, is_org_admin)
ROLE_MAP = {
    "reviewer": ("verification_officer", "DSCC", "যাচাই কর্মকর্তা", "Verification officer", False),
    "approver": ("cro", "DSCC", "সিআরও", "CRO", False),
    "operator": ("data_entry_operator", "DSCC", "ডেটা এন্ট্রি অপারেটর", "Data entry operator", False),
    "tax_officer": ("finance_officer", "DSCC", "অর্থ কর্মকর্তা", "Finance officer", False),
    "admin": ("dscc_admin", "DSCC", "ডিএসসিসি অ্যাডমিন", "DSCC administrator", True),
    "inspector": ("police_inspector", "POLICE", "পুলিশ পরিদর্শক", "Police inspector", False),
    "traffic_countersigner": (
        "police_countersigner",
        "POLICE",
        "পুলিশ প্রতিস্বাক্ষরকারী",
        "Police countersigner",
        False,
    ),
    "enforcement_officer": ("case_officer", "POLICE", "মামলা কর্মকর্তা", "Case officer", False),
    "police": ("police_viewer", "POLICE", "পুলিশ (দর্শক)", "Police viewer", False),
}
KEEP_KIND = {"super_admin": "SYSTEM", "officer": "DSCC", "auditor": "DSCC"}
ORGS = (
    ("DSCC", "DSCC", "ঢাকা দক্ষিণ সিটি কর্পোরেশন", "Dhaka South City Corporation"),
    ("POLICE", "POLICE", "বাংলাদেশ পুলিশ (ট্রাফিক)", "Bangladesh Police (Traffic)"),
    ("TREASURY", "TREASURY", "সরকারি কোষাগার", "Government treasury"),
    ("CITIZEN", "CITIZEN", "নাগরিক", "Citizens"),
)


def forwards(apps, schema_editor):
    organisation = apps.get_model("iam", "Organisation")
    user = apps.get_model("iam", "User")
    role = apps.get_model("iam", "Role")
    user_role = apps.get_model("iam", "UserRole")
    orgs = {}
    for code, kind, bn, en in ORGS:
        orgs[code], _ = organisation.objects.get_or_create(
            code=code, defaults={"kind": kind, "name_bn": bn, "name_en": en}
        )
    # roles: rename the Revision R codes, give every role its kind
    for old, (new, kind, bn, en, is_admin) in ROLE_MAP.items():
        row = role.objects.filter(code=old).first()
        if row is None or role.objects.filter(code=new).exists():
            continue
        row.code, row.organisation_kind, row.is_org_admin = new, kind, is_admin
        row.name_bn, row.name_en = bn, en
        row.save()
    for code, kind in KEEP_KIND.items():
        role.objects.filter(code=code).update(organisation_kind=kind)
    # users: citizens to CITIZEN; staff to POLICE when every role they hold is a police role,
    # otherwise to DSCC with their police roles ended (a mixed holder was a dev/admin account)
    police_roles = set(role.objects.filter(organisation_kind="POLICE").values_list("pk", flat=True))
    for u in user.objects.all():
        if u.user_type == "CITIZEN":
            u.organisation = orgs["CITIZEN"]
        else:
            held = list(user_role.objects.filter(user=u).values_list("role_id", flat=True))
            police_only = bool(held) and all(r in police_roles for r in held)
            u.organisation = orgs["POLICE"] if police_only else orgs["DSCC"]
            if not police_only:
                user_role.objects.filter(user=u, role_id__in=police_roles).delete()
        u.save(update_fields=["organisation"])


def backwards(apps, schema_editor):
    role = apps.get_model("iam", "Role")
    for old, (new, *_rest) in ROLE_MAP.items():
        if role.objects.filter(code=new).exists() and not role.objects.filter(code=old).exists():
            role.objects.filter(code=new).update(code=old)


class Migration(migrations.Migration):
    dependencies = [("iam", "0008_w11_organisations")]
    operations = [migrations.RunPython(forwards, backwards)]
