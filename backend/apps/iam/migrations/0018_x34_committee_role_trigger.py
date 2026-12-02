"""X3.4: a COMMITTEE role is held by Committee, DSCC or Police users (the database rule that
mirrors ``iam.models.role_fits``, ADR-X34). Reversing restores the W1.1 rule; grants made under
the new rule stay in place (the triggers check only on insert and change)."""

from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION iam_role_kind_ok(role_kind text, org_kind text) RETURNS boolean AS $$
    SELECT CASE
        WHEN role_kind = 'COMMITTEE' THEN org_kind IN ('COMMITTEE', 'DSCC', 'POLICE')
        ELSE role_kind = org_kind OR (role_kind = 'SYSTEM' AND org_kind = 'DSCC')
    END;
$$ LANGUAGE sql IMMUTABLE;
"""
BACKWARD = """
CREATE OR REPLACE FUNCTION iam_role_kind_ok(role_kind text, org_kind text) RETURNS boolean AS $$
    SELECT role_kind = org_kind OR (role_kind = 'SYSTEM' AND org_kind = 'DSCC');
$$ LANGUAGE sql IMMUTABLE;
"""


class Migration(migrations.Migration):
    dependencies = [("iam", "0017_x34_committee")]
    operations = [migrations.RunSQL(FORWARD, BACKWARD)]
