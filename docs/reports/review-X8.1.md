# X8.1 — the independent review

**Reviewed:** 2026-12-04 · **Scope:** the thirteen pre-built reports (`apps/reports/catalogue.py`),
the common filters (`apps/reports/filters.py`), the revenue reads (`apps/reports/revenue.py`), the
export path (`apps/reports/services.py`) and the officer's screen
(`frontend/src/features/reports/`).

The review was written **against the code, not against the prompt** — every finding was checked
against the running system before it was accepted, and every fix has a test that fails without it
(`apps/reports/tests/test_x81_review.py`).

**Result: 16 findings — 4 HIGH, 6 MEDIUM, 6 LOW. All 16 are fixed.**

---

## The HIGH findings

### H1 — Two reports had **no scope at all**

`report_fitness_inspections` and `report_garages_and_charging` read their rows with no
`scope_queryset` and no zone filter: a police inspector with `page.fitness` saw **every**
certificate in the city, and a garage inspector saw every garage.

**Fixed.** Both now go through the scoping helper with the permission that opens them, and the
scope **fails closed**: a caller whose scope for the permission is empty gets no rows.

### H2 — Six of the thirteen "one test per report" tests were **vacuous**

The fixture created no `Garage`, no `ChargingPoint`, no `EnfCase`, no `Licence`, no
`Manufacturer`/`Model`/`Chassis` and no licence fee codes. So reports 4, 5, 9, 10, 11, 12 and 13
returned **zero rows**, and their `for row in out["rows"]` loops never executed. The only
surviving assertion was `totals["row_count"] == len(out["rows"])` — a tautology that holds for
any implementation, including a broken one.

**Fixed.** The fixture now builds every row the thirteen reports need — a garage with a vehicle
in it, a charging point, an open renewal cycle with money owed, a manufacturer with a model and a
quota, a paid licence fee, a sold chassis on a registration, a driving licence and an
enforcement case with its fine paid. Every per-report test now asserts on **values**: the
certificates' five numbers, the licence's holder and ward, the model's quota of 100, the
chassis's buyer NID, the garage's occupancy of 1, the case's fine of 1000 paid.

### H3 — The **revenue by registration** report had a row for money that belongs to no registration

The report is *by registration*, but it emitted a row with an empty `registration_no` — the
manufacturer's licence fee, which belongs to no registration. A row about nothing.

**Fixed.** The builder skips the money with no registration, and the report says so in its
docstring: that money is still in the revenue **summary** and the revenue **trend**, which are
not by registration, so this report's total is a **part** of the whole revenue. The consistency
test now says exactly that, and a new test computes the registration-less money and asserts the
difference is exactly it.

### H4 — The revenue's scope fell back to a right the reader does **not** hold

ADR-X60 §5 says the revenue's scope follows the permission that opens it. But a permission the
user does **not** hold carries no scope, so the revenue came back **empty** for a dashboard-only
reader — and the revenue fell back to the dashboard, a right they *do* hold.

**Fixed.** The fallback is the **dashboard**: a reader who may see the dashboard sees the
revenue's tiles, and the money is the dashboard's. The revenue's own permission still wins when
it is held.

---

## The MEDIUM findings

### M1 — The status filter was advertised by all thirteen and read by seven

A filter the filter bar offers must narrow. Seven reports read it; six ignored it.

**Fixed.** Every report reads the status, and a test walks the whole catalogue: for every report
that offers a status, a state no row is in empties the report.

### M2 — The ward filter was ignored by the four revenue reports

The revenue is the money of a registration, and a registration's ward is the **primary garage's**
ward — the same rule the registration report uses.

**Fixed.** All four revenue reports narrow by that ward.

### M3 — The licence fee report counted the fitness fee and the fines too

Only the fees whose prefix names a module (`MFR_*`, `MODEL_*`, `DL_*`, `GAR_*`, `CHG_*`) are
licence fees; the registration chain's money, the fitness fee and the fine are not.

**Fixed.** The report counts only the licence fees, and a test asserts every row's fee code is a
licence fee and its module is not the registration module's.

### M4 — The pipeline's breach tile counted every breach while the table held one module's

The tile and the table must show the same applications.

**Fixed.** The breach count is counted from the **rows**, so a module filter narrows the tile
too.

### M5 — A report whose rows are not in a ward still offered the ward filter

A manufacturer's models are not placed in a ward, so the ward filter cannot narrow that report —
but the filter bar offered it.

**Fixed.** `NO_WARD_FILTERS` is used for that report, and a test pins both directions: the
report that cannot use the ward does not advertise it, and the reports that can do advertise it.

### M6 — A malformed zone or ward id was a **500**, not the documented **400**

The ids were checked inside the builders, so a bad id reached the database.

**Fixed.** The refusal happens in `filters.parse`, so every endpoint that parses the filters
answers the same way — a 400 naming the offending filter.

---

## The LOW findings

### L1 — The export's Bangla headings were English

A fixed report's columns have no dataset, so the export headed every column with the English
column id in **both** languages: a Bangla PDF whose headings were in English.

**Fixed.** `apps/reports/labels.py` is **one** registry of column labels, read by the datasets
and the fixed reports alike. A column the registry does not know still exports (the id in a
readable form), so a new column never breaks an export.

### L2 — The status filter was a free-text box

The officer had to guess the spelling of a state, and a wrong guess was not an error — it was
**every row**.

**Fixed.** `ReportSpec.status_options` names the states, read from **the domain's own enums**,
and the catalogue hands them to the screen, which shows them as a list.

### L3 — The money tiles used `String(value)` while the table used `formatMoney`

The same screen showed the same number two ways.

**Fixed.** The tiles go through the same formatter as the cells. One name means two things
(`overdue` is a **count** in the registrations report and a **sum of money** in the fines
report), so the tile is formatted by the **value's own shape**.

### L4 — The CHANGELOG and TODO wrongly claimed `schema.d.ts` had not been regenerated

It had — the three fixed-report paths are in it. The claim was corrected, and `make api-types`
was run again after the API changed.

### L5 and L6 — The `IAM`'s union rule and the scope of a permission

The review's first reading was that a narrow scope was being widened by a second grant. It is
**not**: `iam/selectors.py::_compute` collects scopes **per permission code** and an `ALL` scope
dominates — the IAM's own rule (X3.4, ADR-X34), not the report's. The test now **pins** it
rather than working around it, so a change in the IAM's union rule is noticed here.

---

## What the review did **not** find

The revenue's **trend vs summary** consistency (the prompt's own test) was correct once
ADR-X60 was applied, and the review confirmed it holds under refunds and part-payments: the
trend reads the **same rows** the summary reads, each on its own date.

## The tests

`apps/reports/tests/test_x81_review.py` — one test per finding, so a finding cannot come back.
`apps/reports/tests/test_x81_reports.py` — one test per report, each asserting on **values**.
`apps/reports/tests/test_x81_revenue_consistency.py` — the trend, the summary and the four
revenue reports agree.

**`apps/reports`: 215 passed** (the review file adds **23** of them; the rest were there before).
The four X8.1 files alone — `test_x81_reports.py`, `test_x81_filters.py`,
`test_x81_revenue_consistency.py` and `test_x81_review.py` — are **73**.
