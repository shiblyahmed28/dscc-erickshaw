from django.db import migrations

# Extensions required by DATABASE.md §1. They may already exist (infra/postgres/init runs the same
# statements on an empty dev volume); fresh test databases get them from this migration.
# Reverse is a no-op on purpose: other apps may depend on the extensions.


class Migration(migrations.Migration):
    initial = True
    dependencies: list[tuple[str, str]] = []

    operations = [
        migrations.RunSQL(
            sql=(
                "CREATE EXTENSION IF NOT EXISTS postgis;"
                "CREATE EXTENSION IF NOT EXISTS btree_gist;"
                "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
                "CREATE EXTENSION IF NOT EXISTS unaccent;"
            ),
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
