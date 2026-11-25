"""W3.1: every fee type, invoice and Mushak-6.3 has a payee; Mushak serials run per payee.

Reversing re-creates the unique (fiscal year, seq): it fails once DSCC and the treasury both hold a
Mushak with the same number in one year, so reverse only before treasury Mushaks are issued."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("finance", "0011_w31_seed_payees_backfill")]

    operations = [
        migrations.AlterField(
            model_name="feetype",
            name="payee",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="fee_types",
                to="finance.payee",
            ),
        ),
        migrations.AlterField(
            model_name="invoice",
            name="payee",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="invoices",
                to="finance.payee",
            ),
        ),
        migrations.AlterField(
            model_name="mushak63",
            name="payee",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="mushaks",
                to="finance.payee",
            ),
        ),
        migrations.RemoveConstraint(model_name="mushak63", name="finance_mushak_fy_seq"),
        migrations.AddConstraint(
            model_name="mushak63",
            constraint=models.UniqueConstraint(
                fields=("payee", "fiscal_year", "seq"), name="finance_mushak_payee_fy_seq"
            ),
        ),
    ]
