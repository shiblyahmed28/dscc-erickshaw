# Fixtures

- `regulatory_rules.json`: regulatory rules from `docs/BUSINESS_RULES.md` §2 (`make seed`).
- `holidays_2026.json`: **fixed-date national days only**, each marked `"verify": true`.
  The loaded rows carry a "[to verify]" suffix in their notes until a human checks them.

## Loading the official holiday list (human task)

1. Take the Government's official holiday notification for the year.
2. Add every holiday to `holidays_<year>.json` (fixed dates **and** lunar/religious ones) and remove
   `"verify": true` from the ones you have checked. Delete entries that are wrong.
3. Run `make seed` (or `docker compose exec backend python manage.py seed_calendar --year 2026`).
   Re-running is safe; it updates rows in place.
4. Special working days (a Saturday that is a working day) are entries with `"is_working_day": true`.

Weekends (Friday and Saturday) are the default rule and need no rows.
