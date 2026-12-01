"""X1.3: the fine each offence carried becomes its first version (effective from the Gazette
date, the same start as the FINE fee row); the repeat amount starts equal to the fine until the
Police set one. Rule 19 is named on every offence, and the broken Bangla of R19-SIGNAL is fixed.
Cases filed before keep their amount and point at that first version."""

from datetime import date

from django.db import migrations

FROM_GAZETTE = date(2026, 10, 29)
RULE_REF = "Rule 19, S.R.O. 384-Law/2026"
SIGNAL_BN = "ট্রাফিক সংকেত অমান্য করা"


def forwards(apps, schema_editor):
    Offence = apps.get_model("enforcement", "EnfOffenceType")
    Fine = apps.get_model("enforcement", "EnfOffenceFine")
    Case = apps.get_model("enforcement", "EnfCase")
    for offence in Offence.objects.all():
        if offence.offence_code == "R19-SIGNAL":
            offence.title_bn = SIGNAL_BN
            offence.description_bn = f"{SIGNAL_BN} — Rule 19 offence."
        if not offence.rule_ref:
            offence.rule_ref = RULE_REF
        offence.save(update_fields=["title_bn", "description_bn", "rule_ref"])
        if Fine.objects.filter(offence_type=offence).exists():
            continue
        first = Fine.objects.create(
            code=offence.offence_code,
            offence_type=offence,
            fine_amount=offence.fine_amount,
            repeat_amount=offence.fine_amount,
            vat_applicable=False,
            effective_from=FROM_GAZETTE,
            effective_to=None,
            created_at=offence.created_at,
            updated_at=offence.updated_at,
        )
        Case.objects.filter(offence_type=offence, offence_fine__isnull=True).update(
            offence_fine=first
        )


def backwards(apps, schema_editor):
    Case = apps.get_model("enforcement", "EnfCase")
    Fine = apps.get_model("enforcement", "EnfOffenceFine")
    Case.objects.update(offence_fine=None)
    Fine.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("enforcement", "0004_x13_offence_fines")]

    operations = [migrations.RunPython(forwards, backwards)]
