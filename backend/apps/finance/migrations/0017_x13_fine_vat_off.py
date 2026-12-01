"""X1.3: a fine carries no VAT or Tax unless the Police switch it on (ADR-X19). The FINE fee rows
that nobody has changed since they were seeded get both flags off, as ``seed_fees`` now seeds
them; a row a person edited is left as it is. Reversible: the flags go back on for those rows."""

from django.db import migrations


def _seeded_fine_rows(apps):
    FeeType = apps.get_model("finance", "FeeType")
    return FeeType.objects.filter(code="FINE", updated_by__isnull=True)


def vat_off(apps, schema_editor):
    _seeded_fine_rows(apps).update(vat_applicable=False, tax_applicable=False)


def vat_on(apps, schema_editor):
    _seeded_fine_rows(apps).update(vat_applicable=True, tax_applicable=True)


class Migration(migrations.Migration):
    dependencies = [("finance", "0016_w102_accident")]
    operations = [migrations.RunPython(vat_off, vat_on)]
