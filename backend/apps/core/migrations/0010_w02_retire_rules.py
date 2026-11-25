"""W0.2: three regulatory rules are retired (REVISION_W §3).

* ``SEAT_CAPACITY_DEFAULT``: seats must now be given (2 or 4, set by the manufacturer's allowed
  capacities from W4.1).
* ``FIRST_ISSUE_PRINT_FEES`` and ``RENEWAL_INCLUDES_PRINT_FEES``: the first plate, card and Blue
  Book are free and yearly renewals carry no print fees, so both behave as false and the code
  that read them is gone.

Reverse puts the three rules back with their seeded values (R-era defaults).
"""

from django.db import migrations

RETIRED = {
    "SEAT_CAPACITY_DEFAULT": (
        3,
        "চেসিস তথ্যে যাত্রী আসনের ডিফল্ট সংখ্যা",
        "Default passenger seats on a chassis record",
        "DSCC decision (Revision R, R-D25c)",
    ),
    "FIRST_ISSUE_PRINT_FEES": (
        True,
        "প্রথম নিবন্ধন চালানে প্লেট ও কার্ড ছাপার ফি যুক্ত হবে কি না",
        "Add the plate and card print fees to the registration invoice",
        "DSCC decision (Revision R)",
    ),
    "RENEWAL_INCLUDES_PRINT_FEES": (
        True,
        "বার্ষিক নবায়ন চালানে প্লেট ও কার্ড ছাপার ফি যুক্ত হবে কি না",
        "Add the plate and card print fees to the yearly renewal invoice",
        "DSCC decision (Revision R)",
    ),
}


def retire(apps, schema_editor):
    rule = apps.get_model("core", "RegulatoryRule")
    rule.objects.filter(code__in=RETIRED).delete()


def restore(apps, schema_editor):
    rule = apps.get_model("core", "RegulatoryRule")
    import datetime

    for code, (value, bn, en, ref) in RETIRED.items():
        rule.objects.get_or_create(
            code=code,
            effective_from=datetime.date(2026, 10, 29),
            defaults={
                "value": value,
                "description_bn": bn,
                "description_en": en,
                "gazette_ref": ref,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("core", "0009_r21_staff_profile")]
    operations = [migrations.RunPython(retire, restore)]
