from django.db import migrations

# Versions of one rule code must never overlap (DATABASE.md §3). Raw SQL, reversible
# (AGENTS.md §6). `daterange(from, to, '[)')` with a NULL upper bound is open-ended; btree_gist
# (migration 0001) provides the `=` operator on the varchar code inside the GiST index.


class Migration(migrations.Migration):
    dependencies = [("core", "0002_regulatory_rule")]

    operations = [
        migrations.RunSQL(
            sql="""
                ALTER TABLE core_regulatory_rule
                ADD CONSTRAINT core_rule_no_overlap
                EXCLUDE USING gist (code WITH =, daterange(effective_from, effective_to, '[)') WITH &&);
            """,
            reverse_sql="ALTER TABLE core_regulatory_rule DROP CONSTRAINT core_rule_no_overlap;",
        ),
    ]
