"""W1.1 (3/3): every user has an organisation; a role is only held by users of its kind (trigger)."""

from django.db import migrations, models

TRIGGER_SQL = """
CREATE FUNCTION iam_role_kind_ok(role_kind text, org_kind text) RETURNS boolean AS $$
    SELECT role_kind = org_kind OR (role_kind = 'SYSTEM' AND org_kind = 'DSCC');
$$ LANGUAGE sql IMMUTABLE;

CREATE FUNCTION iam_userrole_kind_check() RETURNS trigger AS $$
DECLARE rk text; ok text;
BEGIN
    SELECT r.organisation_kind INTO rk FROM iam_role r WHERE r.id = NEW.role_id;
    SELECT o.kind INTO ok FROM iam_user u JOIN iam_organisation o ON o.id = u.organisation_id
        WHERE u.id = NEW.user_id;
    IF NOT iam_role_kind_ok(rk, ok) THEN
        RAISE EXCEPTION 'role of kind % cannot be granted to a user of an organisation of kind %',
            rk, ok USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER iam_userrole_kind_trg BEFORE INSERT OR UPDATE OF role_id, user_id ON iam_userrole
    FOR EACH ROW EXECUTE FUNCTION iam_userrole_kind_check();

CREATE FUNCTION iam_user_org_change_check() RETURNS trigger AS $$
DECLARE ok text;
BEGIN
    SELECT kind INTO ok FROM iam_organisation WHERE id = NEW.organisation_id;
    IF EXISTS (SELECT 1 FROM iam_userrole ur JOIN iam_role r ON r.id = ur.role_id
               WHERE ur.user_id = NEW.id AND NOT iam_role_kind_ok(r.organisation_kind, ok)) THEN
        RAISE EXCEPTION 'the user holds roles of another organisation kind' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER iam_user_org_change_trg BEFORE UPDATE OF organisation_id ON iam_user
    FOR EACH ROW WHEN (OLD.organisation_id IS DISTINCT FROM NEW.organisation_id)
    EXECUTE FUNCTION iam_user_org_change_check();

CREATE FUNCTION iam_role_kind_change_check() RETURNS trigger AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM iam_userrole ur JOIN iam_user u ON u.id = ur.user_id
               JOIN iam_organisation o ON o.id = u.organisation_id
               WHERE ur.role_id = NEW.id AND NOT iam_role_kind_ok(NEW.organisation_kind, o.kind)) THEN
        RAISE EXCEPTION 'the role is held by users of another organisation kind'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

CREATE TRIGGER iam_role_kind_change_trg BEFORE UPDATE OF organisation_kind ON iam_role
    FOR EACH ROW WHEN (OLD.organisation_kind IS DISTINCT FROM NEW.organisation_kind)
    EXECUTE FUNCTION iam_role_kind_change_check();
"""
TRIGGER_REVERSE = """
DROP TRIGGER IF EXISTS iam_role_kind_change_trg ON iam_role;
DROP TRIGGER IF EXISTS iam_user_org_change_trg ON iam_user;
DROP TRIGGER IF EXISTS iam_userrole_kind_trg ON iam_userrole;
DROP FUNCTION IF EXISTS iam_role_kind_change_check();
DROP FUNCTION IF EXISTS iam_user_org_change_check();
DROP FUNCTION IF EXISTS iam_userrole_kind_check();
DROP FUNCTION IF EXISTS iam_role_kind_ok(text, text);
"""


class Migration(migrations.Migration):
    dependencies = [("iam", "0009_w11_role_mapping")]
    operations = [
        migrations.AddConstraint(
            model_name="user",
            constraint=models.CheckConstraint(
                condition=models.Q(("organisation__isnull", False)),
                name="iam_user_has_organisation",
            ),
        ),
        migrations.RunSQL(TRIGGER_SQL, TRIGGER_REVERSE),
    ]
