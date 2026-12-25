# Browser tests (Playwright)

Run them with the stack up (`make up`, the frontend profile) after `make seed-dev-users`:

```bash
make e2e                                                   # every spec, one at a time
docker compose --profile e2e run --rm e2e e2e/billing.spec.ts   # one spec
make e2e-style STYLE=poth                                  # the smoke walk in one UI style (e2e/style/)
make e2e-style STYLE=poth FULL=1                           # the whole suite in that style (default look set for the run, then restored; ADR-X110)
```

They run **one spec at a time**: they sign in as the same test officer and share one mailbox,
Keycloak session and development database. They write synthetic data into that database.

A failed test is not retried. The browser has a network of its own, and `infra/e2e/forward.mjs`
passes the localhost ports on to the services: on the computer's own network, any container that
starts or stops makes Chrome drop its requests (`net::ERR_NETWORK_CHANGED`). Do not edit files under
`frontend/` or `backend/` during a run: the development servers reload.

## One development setting they need

There is one test officer, who both inspects and countersigns. The Police rule forbids that by
default, so `approvals`, `appeals`, `billing` (registration fee) and `fitness` need the setting
**`COUNTERSIGN_SAME_OFFICER_ALLOWED` on in the local development database** (decided by the
developer, 2026-11-30; never on a server). The test officer may not change Police settings, so set
it once (again after a database reset):

```bash
docker compose exec -T backend python manage.py shell -c '
from django.conf import settings
assert settings.DEBUG, "development only"
from apps.core import settings_services
settings_services.change_setting(actor=None, key="COUNTERSIGN_SAME_OFFICER_ALLOWED", value=True,
    effective_from=None, reason="local e2e: one test officer inspects and countersigns", dry_run=False)'
```

To turn it off again, run the same with `value=False`. The two-officer rule itself is tested by
the backend (`apps/compliance/tests/test_w62.py`). Re-inspection stays at its default (off); the
path with it on is tested in `apps/police/tests/test_w6_audit.py`.

## The Police test account

`workflows/service-changes` opens the fitness renewal window, which is a **Police** setting. It signs
in as `e2e.police@dscc.local` (`police_admin`, no TOTP, same `DEV_SEED_PASSWORD`), changes
`FITNESS_RENEWAL_REMINDER_DAYS` and puts the old value back at the end. On a database made before
2026-12-25 create the account once with `make seed-dev-users`. If a run was killed in the middle,
look at that setting (default 60, 30, 7).

## Limits that can make a repeated run fail

The daily e-mail cap (`EMAIL_MAX_PER_DAY`) does not apply with `EMAIL_MODE=mailpit` (ADR-X15), so a
day of test runs no longer holds mail back. Restart `worker` after pulling a change to it.

The sign-up, one-time code and set-password routes allow 60 requests an hour from one address
(`SignupIPThrottle`). One full run uses about 20, plus any single-spec runs, so **a third full run
within an hour is likely to fail** (unless you set `SIGNUP_MAX_PER_IP_PER_HOUR=300` in your local `.env`, dev only; `make e2e` warns when it is lower) with 429 (seen 2026-11-30: `citizen-apply` showed "too many
requests"; a spec that books an inspection fails at set-password). Wait for the hour to pass; do
not raise or clear the limit.

The one-time code limit per address is `OTP_MAX_PER_IP_PER_HOUR` (development only, default 5;
production stays at 5). **Set `OTP_MAX_PER_IP_PER_HOUR=200` in your local `.env`** and recreate the
backend before a full run. A step that hits it fails at once with `OTP_RATE_LIMIT` and this advice.
