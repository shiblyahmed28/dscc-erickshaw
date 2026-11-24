from django.db import migrations

# Versions of the tax setting must never overlap (same rule and pattern as the fee types, 0002).


class Migration(migrations.Migration):
    dependencies = [("finance", "0005_r41_vat_tax")]

    operations = [
        migrations.RunSQL(
            sql="""
                ALTER TABLE finance_tax_setting
                ADD CONSTRAINT finance_tax_no_overlap
                EXCLUDE USING gist (code WITH =, daterange(effective_from, effective_to, '[)') WITH &&);
            """,
            reverse_sql="ALTER TABLE finance_tax_setting DROP CONSTRAINT finance_tax_no_overlap;",
        ),
    ]
