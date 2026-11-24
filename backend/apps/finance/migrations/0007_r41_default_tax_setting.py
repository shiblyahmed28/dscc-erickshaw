from datetime import date
from decimal import Decimal

from django.db import migrations

# Every database gets the starting setting: VAT 15 %, Tax 0 (no legal basis for a 15 % tax was
# found; DSCC finance must confirm, ADR-R-008). Changes are made through the settings page.


def create_default(apps, schema_editor):
    TaxSetting = apps.get_model("finance", "TaxSetting")
    if TaxSetting.objects.exists():
        return
    TaxSetting.objects.create(
        code="TAX",
        vat_rate=Decimal("15.00"),
        tax_mode="PERCENT",
        tax_value=Decimal("0"),
        show_tax_when_zero=False,
        gazette_ref="DSCC decision (Revision R, R-D34v)",
        effective_from=date(2026, 10, 29),
    )


def remove_default(apps, schema_editor):
    apps.get_model("finance", "TaxSetting").objects.filter(
        gazette_ref="DSCC decision (Revision R, R-D34v)"
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("finance", "0006_r41_tax_exclusion")]
    operations = [migrations.RunPython(create_default, remove_default)]
