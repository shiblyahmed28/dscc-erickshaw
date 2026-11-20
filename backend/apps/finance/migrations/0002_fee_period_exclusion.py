from django.db import migrations

# Versions of one fee code must never overlap (DATABASE.md §10). Raw SQL, reversible
# (AGENTS.md §6); same pattern as core/0003 (btree_gist gives `=` on the varchar code).


class Migration(migrations.Migration):
    dependencies = [("finance", "0001_initial")]

    operations = [
        migrations.RunSQL(
            sql="""
                ALTER TABLE finance_fee_type
                ADD CONSTRAINT finance_fee_no_overlap
                EXCLUDE USING gist (code WITH =, daterange(effective_from, effective_to, '[)') WITH &&);
            """,
            reverse_sql="ALTER TABLE finance_fee_type DROP CONSTRAINT finance_fee_no_overlap;",
        ),
    ]
