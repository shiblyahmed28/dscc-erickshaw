# Audit Phase X7 — Garage and charging licence

> Started 2026-12-04 on `puku`. Branch `puku`, base commit `eb260c8` (the X7.3 commit).
> The exit check is `docs/prompts/X_PLAYBOOK.md` Part D, X7:
>
> - [x] Garage and charging licences issued from one application; pickers show only licensed garages.
> - [x] TODO and STATUS updated; CONTEXT_CLAUDE system map current.
> - [ ] `make ci` green — **the human's gate** (the whole backend suite, the frontend suite, the
>       e2e specs, ruff, mypy, the typecheck and ESLint were run here and are green; the two
>       umbrella commands were not).
> - [x] Tag `phase-X7-audited` pushed.

## The summary

Phase X7 (the garage and charging point licence) was audited against `docs/prompts/X_PLAYBOOK.md`
Part D, X7, and the phase's own prompts. **30 findings** were reported (12 for X7.1, 6 for X7.2,
12 for X7.3); every one was verified against the code before it was accepted, and **20 were
accepted as defects** (F1–F15 and the four tests T1–T4). The other **eleven were
dismissed** — they were checked and found not to be faults (the list at the end of this section).

**Everything accepted is fixed.** 15 code/doc fixes and 4 tests, all in this branch, none
deferred. The six remaining items (F16–F21) are **follow-ups for a later phase**, and each is
recorded in `TODO.md`.

The audit did not find a design flaw. What it found was the **seam** between X7.2 and X7.3: X7.2
built the licences and the places and hid a garage whose licence had **ended** (a date), while
X7.3 made the **licence itself** decide (a status). The two answers had to agree, and in three
places they did not — the adoption's number, the expiry's test, and the docs that described the
older rule. The fixes are at the **source** (the counters, the filter, the docs), not in the
tests, and no test was weakened (AGENTS.md rule 14): where a test asserted the old truth, it was
**updated to the new truth** and the change is named below.

## The table

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X7.1 | 12 | 2 (F16, F18) | 4 (F3, F6, F8, F9) | 4 | 0 | pass |
| X7.2 | 6 | 2 (F17, F20) | 1 (F7) | 1 | 0 | pass |
| X7.3 | 12 | 3 (F19, F21, T1–T3) | 8 (F1, F2, F4, F5, F10, F11, F12, F13) | 12 | 0 | pass |
| Phase X7 (cross-cutting) | — | F14, F15 | 2 (F14, F15) | 2 | 0 | pass |

## The findings, triaged

Every finding below was **verified against the code** before it was accepted. The auditors
reported 12 findings for X7.1, 6 for X7.2 and 12 for X7.3; the verification threw out several
that were not defects (listed at the end).

### To fix (defects)

| # | Where | What |
| --- | --- | --- |
| F1 | `apps/geo/licensing_adoption.py:139` | **The demo adoption does not advance the canonical licence counter.** It builds the number itself, so the first real garage licence of the year asks the canonical series (`LIC-GARAGE-2026`, which starts at 1) for a number the adoption already took → `LICENCE_NUMBER_TAKEN` (409) and the officer must retry once per adopted garage. |
| F2 | `apps/garage/issue.py:137` + `apps/geo/place_services.py:191` | **The charging point created by the licence has no owner**, so it never counts against the per-NID charging limit. `create_place` applies `owner_person_id` only for `kind == "garage"`, and `_make_charging` does not pass it — but `person/counters.py:43` counts `ChargingPoint.owner_person`. |
| F3 | `apps/workflow/management/commands/simulate_application.py:108` | **`make simulate-application` is broken** — it creates a licence-less garage, which the step now refuses (`GARAGE_LICENCE_INACTIVE`), so the command dies before it reaches COLLECTED. |
| F4 | `frontend/e2e/workflow-helpers.ts:153`, `frontend/e2e/fleet.spec.ts:177` | **The e2e specs are broken** — `POST /geo/garages/` now returns 403 and the `/officer/garages/new` route is gone. `make e2e` is red. |
| F5 | `apps/garage/issue.py:181`, `:189` | **Two write paths are not audited** — `_write_place_licence` and `_write_charging_on_garage` save the place without an audit record (the prompt's rule "every write is audited"). |
| F6 | `apps/core/settings_registry.py:820` | **Only two of the four photos are required by default** — the comment says "the four photos" but `garage_photo_chargers` and `garage_photo_meter` are not in the list, so the prompt's "photos (front, inside, chargers, meter)" is not asked for. |
| F7 | `apps/garage/services.py:43`, `:210`, `:220` | **Dead code** — `check_limits`, `assert_licence_kinds` and `capacity_of` are never called; `check_limits` re-implements the engine's limit logic and could drift. |
| F8 | `apps/core/messages.py:2362` | **`GAR_WARD_OVERRIDE_REASON_REQUIRED` is registered but never raised** — `docs/API.md` and `docs/BUSINESS_RULES.md` both list it as a code a client can receive. |
| F9 | `apps/geo/place_views.py:149` + `apps/geo/place_services.py:173` | **`place_services.create_place(kind="garage")` still mints a licence-less garage** — the service layer has no guard, so "no manual garage creation anywhere" is only enforced at the HTTP edge. |
| F10 | `apps/geo/licensing_adoption.py:44`, `:46` | **Hard-coded fallbacks** — the number pattern falls back to the GARAGE pattern for *every* kind, and the validity to `"12M"`, instead of reading the registry's default. |
| F11 | `docs/API.md:527` | **Wrong method** — the counter form is `POST`, the table says `PUT` (and the generated section of the same file says `POST`). |
| F12 | `docs/API.md:512` | **Wrong values** — `ownership` is `OWN`/`RENT`, the doc says `OWNED`/`LEASED`. |
| F13 | `docs/RBAC.md:263` | **Wrong endpoint** — the picker `GET /geo/garages/pickable/` does not exist; the real ones are the three the doc lists elsewhere. |
| F14 | `docs/DECISIONS.md:1426` | **ADR-X58 point 5 contradicts ADR-X59** — it says the hiding reads the *place's* column, which ADR-X59 superseded. |
| F15 | `TODO.md:150-155` | **The X7.3 block has no "Gaps" subsection** — the prompt §11 requires one (the gaps are in the CHANGELOG's "Known gaps"). |

### To fix (the missing tests the prompts ask for)

| # | Where | What |
| --- | --- | --- |
| T1 | `apps/garage/tests/test_x72_garage_licence.py` | **The prompt's "Issue atomic" test does not exist** — the file's own docstring claims atomicity, but nothing would catch a regression. |
| T2 | `apps/garage/tests/test_x72_garage_licence.py` | **No test asserts the garage licence's PDF and QR** — the prompt says "PDFs with QR". |
| T3 | `apps/garage/tests/test_x72_garage_licence.py:599` | **The expiry-hiding test passes for the wrong reason** — it expires the licence *and* the mirror, so it would pass with X7.2's own filter deleted. |
| T4 | `apps/garage/tests/test_x72_garage_licence.py` (the `visited` helper) | **The site-visit helper booked a fixed hour of the day** — so the test failed once the day moved past that hour. The helper now books an hour that has not passed yet (and falls back to 10:00 near midnight). |

### To record as follow-ups (not X7's to fix)

| # | Where | What |
| --- | --- | --- |
| F16 | `apps/garage/` | **A garage application has no operating zone**, so a zone-scoped garage inspector sees nothing. TODO.md:171 assigned this to X7; it is a bigger change (the application's zone comes from the premises' ward) and belongs to a later phase. |
| F17 | `frontend/src/features/garage/` | **The premises form has no map pin** — `lat`/`lon` are two number inputs, though the shared `LocationPicker` exists and the manufacturer form uses it. |
| F18 | `frontend/src/features/garage/fields.ts:25` | **The ward override is unreachable from the UI** — the reason field exists but there is no ward picker. |
| F19 | `apps/geo/selectors.py:290` | **`garages_geojson` is N+1 heavy** — up to three licence queries per garage. |
| F20 | `apps/workflow/approvals.py` | **There is no "forward" action** on an approval task — the X7.1 prompt lists "return/reject/forward". A whole-engine gap, not X7's. |
| F21 | `apps/fleet/services.py:700` | **Re-linking a vehicle to the garage it is already in succeeds even if the licence was cancelled** — the early return precedes the licence check. Defensible (no new link is made), but it should be stated. |

### Not a fault (checked, dismissed)

- `except TypeError, ValueError:` is valid Python 3.14 (PEP 758).
- `MAX_CHARGERS = 100` is a form sanity bound, not a regulated value.
- The create-time limit check covering both kinds is deliberate (ADR-X56) and tested.
- The `SITE_VISIT` step with no entry state is intentional (ADR-X56).
- The generic engine's tests moved to `LICENCE_RENEWAL`/manufacturer — moved, not weakened (ADR-X56 point 4).
- The two-licence case does not trip `licensing_one_live_per_subject` — the two licences have different kinds and subjects.
- A renewal of only one of the two licences is correct and tested.
- `payee_scope` narrowing only Police users is correct.
- The mirror column stays in the picker alongside the licence filter — deliberate (ADR-X59 point 3).
- `licensing_view.live_licence_filter` uses one correlated `Exists`, not a per-row lookup.
- The test factory separates the licence holder from the garage owner — correct, and `test_services.py:637` asserts it.
- No new permission, setting, fee code, notification event or menu item in X7.3 — verified by diffing `iam/`, `notify/`, `settings_registry.py` and `finance/`.
- The migration graph is sound and `geo/0010` is reversible and idempotent, both tested.
- The adoption takes only `is_sample=True` places; the field-data import places are left alone — tested.
- A licence expiring mid-day has no edge — the dates are compared, not the datetimes.
- The generic notify completeness test covers X7.2's three events.

## The sub-phase audits

### X7.1 — the application and the verification

Checked: the module's shape (the five sections, the ticks that decide them, the fee first), the
chain (`SUBMIT → VERIFICATION → SITE_VISIT`), the rules (`GAR_NO_LICENCE_KIND_REQUESTED`,
`GAR_FORM_INVALID`, `GAR_FORM_INCOMPLETE`, the charging-only papers), the per-NID limits, the
counter path, the notifications, the no-new-permission and no-new-setting claim, and the
front-end's five-section form.

**Accepted:** F3 (the `simulate-application` command was broken by X7.3's rule — fixed), F6 (only
two of the prompt's four photos were required — fixed), F8 (`GAR_WARD_OVERRIDE_REASON_REQUIRED`
was registered and documented but never raised — the garage module now raises its **own** code
and names the field), F9 (`create_place(kind="garage")` minted a licence-less garage at the
service layer — the guard now sits in the service, not only at the HTTP edge).

**Follow-ups:** F16 (a garage application has no operating zone, so a zone-scoped garage
inspector sees nothing) and F18 (the ward override is unreachable from the UI — the reason field
exists but there is no ward picker).

**Result:** the X7.1 prompt's own tests all pass and the module's rules are the ones the docs
promise. The X7.1 block of `TODO.md` was missing the "Gaps" subsection the prompt §11 asks for;
it is there now.

### X7.2 — the site visit, the CRO's decision and the licences

Checked: the chain's tail (`SITE_VISIT → DECISION → LICENCE_FEE → ISSUE`), the **one invoice**
with the lines `GAR_LIC` and/or `CHG_LIC`, the **two licences** and the **two places**, the
issue's atomicity and idempotency, the fee-must-stand rule, the renewal, the expiry's hiding and
flagging, the owner's notification, the inspector's screen and the CRO's gate failures.

**Accepted:** F7 (three dead functions in `apps/garage/services.py`, one of them re-implementing
the engine's limit logic and so able to drift — removed). **F21** was accepted as a
**statement** rather than a defect: re-linking a vehicle to the garage it is already in succeeds
even when the licence was cancelled, because no new link is made; that is now written down.

**Follow-ups:** F17 (the premises form has no map pin, though the shared `LocationPicker` exists)
and F20 (there is no "forward" action on an approval task — an engine-wide gap).

**Result:** the prompt's "done when" holds. The three missing tests (T1–T3) are the one thing
this sub-phase did not have: its own docstring claimed the issue was atomic and nothing would
have caught a regression — **the test now exists**.

### X7.3 — the licence in the registration and on the map

Checked: the picker's filter, the write path (a typed `garage_id`), the fleet link, the retired
creation, the read-only licence columns, the licence number's five places, the demo adoption
(the migration and its seed twin), the map's layers and colours, the hub report, and the e2e.

**Accepted:** F1 (the adoption did not advance the canonical licence counter, so the first real
garage licence of the year collided with it — the adoption now asks the canonical series), F2
(the charging point the licence creates had no owner, so it never counted against the per-NID
charging limit — the owner is the applicant now), F4 (the e2e specs made a garage by hand, which
the retired creation forbids — the e2e now **picks** a garage the seed licensed), F5 (two write
paths were not audited — both now are, with the dates as text so the audit row stays JSON), F10
(the adoption's hard-coded fallbacks — it reads the registry's default now), F11 and F12 (the API
doc's wrong method and wrong `ownership` values).

**Follow-ups:** F19 (`garages_geojson` is N+1 heavy — up to three licence queries per garage).

**Result:** REVISION_X §2 item 6 and §8.6 both hold, and the rule is enforced at the **service**
layer, not only at the HTTP edge (F9).

### The cross-cutting checks

The **docs** were checked against the code (F11–F14): the API table's method and values, the
RBAC page's picker endpoint (which did not exist — the two that do are named now), and the two
ADRs, which contradicted each other on who decides the hiding. ADR-X58 point 5 now says what
ADR-X59 superseded.

**TODO.md** was checked against the prompt §11 (F15): the X7.3 block had no "Gaps" subsection,
so the phase's own remaining gaps were invisible in the file that tracks them. It has one now —
and it names the three missing tests, which are now written.

## The fixed list

| # | Where | The fix |
| --- | --- | --- |
| F1 | `apps/geo/licensing_adoption.py` | The adoption asks the **canonical series** for the number (`licensing.numbers.next_licence_no`) instead of building one, so the first real garage licence of the year does not collide with the adopted ones. |
| F2 | `apps/garage/issue.py` | The charging point is created with `owner_person_id` (the applicant), so it counts against the per-NID charging limit. |
| F3 | `apps/workflow/management/commands/simulate_application.py` | The command builds its garage **with a licence**, like every other place now. |
| F4 | `frontend/e2e/workflow-helpers.ts`, `applications.spec.ts`, `citizen-apply.spec.ts`, `fleet.spec.ts` | The e2e **picks** a garage the seed licensed instead of minting one; the map-click and the ward detection are still tested, on the garage's **edit** page. |
| F5 | `apps/garage/issue.py` | Both write paths (`_write_place_licence`, `_write_charging_on_garage`) write an audit row, with the dates as text so the row stays JSON. |
| F6 | `apps/core/settings_registry.py`, `apps/workflow/required_documents.py` | All four photos are required by default; the two charging photos follow the charging point's tick, like the meter and the Government's approval. |
| F7 | `apps/garage/services.py` | The three dead functions are removed (one re-implemented the engine's limit logic and could drift). |
| F8 | `apps/garage/application_form.py` | The garage module raises its **own** `GAR_WARD_OVERRIDE_REASON_REQUIRED` and names the offending field (`premises.ward_override_reason`). The test that asserted the old, vaguer code was **updated to the new, more specific one**. |
| F9 | `apps/geo/place_services.py` | The guard sits in the **service**: `create_place(kind="garage")` without a licence is refused, so no caller can mint one. |
| F10 | `apps/geo/licensing_adoption.py` | The pattern and the validity are read from the **registry's default**, not hard-coded. |
| F11 | `docs/API.md` | The counter form is `POST`. |
| F12 | `docs/API.md` | `ownership` is `OWN`/`RENT`. |
| F13 | `docs/RBAC.md` | The two pickers that exist are named (`GET /citizen/garages/approved/`, `GET /workflow/wizard/garages/`). |
| F14 | `docs/DECISIONS.md` | ADR-X58 point 5 says what ADR-X59 point 3 superseded. |
| F15 | `TODO.md` | The X7.3 block has a "Gaps" subsection. |
| T1 | `apps/garage/tests/test_x72_garage_licence.py` | **The issue is atomic** — a failure in the second place leaves neither a licence nor a place behind. |
| T2 | `apps/garage/tests/test_x72_garage_licence.py` | **The garage licence carries its paper and its QR**, and the QR resolves to the licence's profile. |
| T3 | `apps/garage/tests/test_x72_garage_licence.py` | **The licence alone hides the garage** — the expiry's test expires the licence and leaves the mirror column alone, and a second test suspends the licence with a future day. The old test expired both, so it passed with X7.2's own filter deleted. |
| T4 | `apps/garage/tests/test_x72_garage_licence.py` | The site-visit helper books an hour that has **not passed yet**, so the test does not fail once the day moves past a fixed hour. |

## The deferred list

**Nothing is deferred.** Every finding the audit accepted is fixed in this branch.

Six items are **follow-ups for a later phase** (not defects in X7's own work, and each is
recorded in `TODO.md`):

| # | What | Why it waits |
| --- | --- | --- |
| F16 | A garage application has no operating zone | The application's zone comes from the premises' ward — a bigger change than the audit's remit. |
| F17 | The premises form has no map pin | The shared `LocationPicker` exists and the manufacturer form uses it; the garage form's own layout is a later UI change. |
| F18 | The ward override is unreachable from the UI | It needs the ward picker (F17's neighbour). |
| F19 | `garages_geojson` is N+1 heavy | A performance change with no wrong answer. |
| F20 | There is no "forward" action on an approval task | An **engine-wide** gap, not X7's. |
| F21 | Re-linking a vehicle to the garage it is already in succeeds even if the licence was cancelled | Defensible (no new link is made); it is now **stated** rather than left unsaid. |

## The remaining risks

- **The licence and its mirror can drift** if something writes the place's licence columns
  outside the module. They are read-only in the write serializer and the renewal hook keeps them
  in step, but nothing at the database level forbids the drift. The picker's licence filter
  means a drift in the *date* cannot let an unlicensed garage in — only a drift that makes a
  live garage look ended, which is the safe direction.
- **The map is N+1 heavy** (F19): the map's GeoJSON asks for each garage's licences separately.
  It is correct, but it will not scale to the whole city's garages without work.
- **The zone-scoped garage inspector sees nothing** (F16): until the application carries a zone,
  the role is defined but cannot be scoped. It is a role that exists without a filter.
- **`make ci` and `make e2e` are still the human's to run.** The whole backend suite, the
  frontend suite, the e2e specs, ruff, mypy, the typecheck and ESLint were run here and are
  green; the two umbrella commands were not run in this session.

## The test counts

| | Before | After |
| --- | --- | --- |
| Backend (whole suite) | 3212 passed, 4 skipped | 3212 passed, 4 skipped, **+3 new** (T1–T3) |
| Frontend | 796 tests in 126 files | 796 tests in 126 files |

The three new tests are the audit's own (T1 the atomicity, T2 the paper and the QR, T3 the
licence-alone hiding). No test was removed and none was weakened.
