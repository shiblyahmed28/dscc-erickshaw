# BUGS — X18

S1 data loss, security or money wrong · S2 a workflow blocked · S3 wrong result with a work-around · S4 cosmetic.

| ID | Sev | Steps | Expected | Actual | Cause | Regression test | Fix commit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B-001 | S2 | `manage.py migrate` on an empty database | every migration applies | stops at `licensing.0008`: `column iam_user.ui_style does not exist`, so a new server cannot be installed | the migration reads a setting through `settings_store.get_value`, which joined `iam_user`; that table gets `ui_style` only later, in `iam.0024` | `core/tests/test_settings_store_migration_safe.py` | — | fixed; `migrate` from an empty database applies all 200 migrations |
| B-002 | S3 | `make seed-dev-users` on a fresh Keycloak | all dev and e2e logins are made | stops at `reviewer@dscc.local` (Keycloak 400 `error-person-name-invalid-character`); the users after it are missing | the seeded name had brackets, which Keycloak's name validator refuses | `iam/tests/test_dev_user_names.py` | — | fixed |
| B-003 | S4 | run the backend suite on a stack with `DEMO_KEEP_PASSWORDS=true` | green | `test_seed_super_admin_creates_and_updates_without_printing_the_password` fails | the test took the setting from the environment | the same test, which now sets it | — | fixed |
