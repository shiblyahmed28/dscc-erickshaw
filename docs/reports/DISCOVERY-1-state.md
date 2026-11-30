# DISCOVERY 1 — state of the repository

Date: 2026-11-30. Branch `kilocode`, HEAD `93bfa82`. Discovery was read-only: this file is the only one I created or edited. No code, config, setting or git state was changed, and nothing was committed.

**Side effects of the two runs that were asked for:**
- `make ci` left every tracked file byte-identical (SHA-256 of all tracked files, before and after).
- `make e2e` writes synthetic data to the dev database and creates test logins. That is part of the command (§3.3).
- The laptop's power profile was raised during the runs and returned to `balanced`.

**Method:** static reads of the code, read-only SQL (`default_transaction_read_only=on`), read-only `manage.py` calls, and one OpenAPI export to the container's `/tmp` (then removed). No subagents. Findings are from reading code unless a row says "test" or "run"; I did not open the screens in a browser.

---

## 1. Git

| Item | Value |
| --- | --- |
| Current branch | `kilocode` (no upstream) |
| `master` | `9afa9be`, same as the local `origin/master` ref |
| Commits on `kilocode`, not on `master` | **39** (269 files, +21,000 / −1,765) |
| Commits on `master`, not on `kilocode` | **0** (a fast-forward is possible) |
| Remote branches that contain HEAD | **none**: by the local refs, the 39 commits exist only on this machine (no `git fetch` was run) |
| Worktrees | one |
| Stash | `stash@{0}` (`9fa2e13`, dated 2026-11-28, "preserve pre-existing edits before W11.1 remediation"): 18 files, +378 / −63, includes `PaymentsPage.tsx` and the finance locales. I did not check whether its content was later redone |

### 1.1 `git status --short` before the runs, by folder

| Folder | Entries |
| --- | --- |
| repository root | `?? docs.zip` (1.0 MB, dated 2026-11-30 15:49; 132 entries, mostly `docs/prompts` and `docs/reports`) |
| all others | clean |

This report is the only new entry that discovery adds.

### 1.2 Tags (25)

| Tags | Date |
| --- | --- |
| `phase-0`, `phase-1` | 2026-11-20 |
| `phase-2`, `phase-3` | 2026-11-21 |
| `phase-R2`, `phase-R3`, `phase-R4`, `phase-R5`, `snapshot-2026-11-24-pre-R07` | 2026-11-24 |
| `snapshot-2026-11-24-1st-demonstration`, `phase-W1`, `phase-W1-audited`, `phase-W2` | 2026-11-25 |
| `phase-W2-audited`, `phase-W3`, `phase-W3-audited`, `phase-W4`, `phase-W4-audited` | 2026-11-26 |
| `phase-W5`, `phase-W5-audited`, `phase-W6`, `phase-W6-audited`, `phase-W7`, `phase-W7-audited` | 2026-11-27 |
| `phase-W8-audited` (on HEAD; there is no `phase-W8`) | 2026-11-30 |

### 1.3 `git log --oneline -40`

The newest 39 lines are on `kilocode` only. The last line is `master`.

```
93bfa82 docs: Phase W8 audit report; documentation up to date through W8
a4a502c fix(compliance): audit Phase W8 — W8.2 gaps and bugs
db8396f fix(workflow): audit Phase W8 — W8.1 gaps and bugs
efcaf0a feat(compliance): complete renewals and registration actions (W8.2)
69a08a0 chore(tooling): run tests with the whole machine in every session
d6f8511 test(e2e): bring the browser tests to the current flow; fix two screen bugs (FX2)
c1c242b feat(workflow): complete the services after registration (W8.1, ADR-W-035)
2807ade chore(test): run the backend tests in parallel (ADR-W-036)
510ccdf fix(reports): exports that are right, filters that apply, scoped by permission (FX3 G3)
91fe43f fix(compliance): reinstate, close or move renewal bills, REN numbers (FX3 G2)
58bd532 fix(ui): enforcement case page; keep the report capacity filter; list change fees (FX3)
a23dd13 fix(workflow): make the services after registration work (FX3 G1)
63d1269 fix(notify): accident and case messages are sent; fine the current owner (FX3)
0282871 fix(person): issue driver licences on approval; scope writes and check licence requirements (FX3-SEC)
b8d05ae fix(enforcement): close the any-invoice payment hole and scope enforcement, exports and dues (FX3-SEC)
0fa6fe3 fix(iam): citizens sign in with their password; check of W8.1-W11.1 recorded (FX2, D8)
7037ef0 test(e2e): counter application specs follow the W5 rules; record the citizen sign-in bug (FX2)
6d9b355 feat(iam): separate per-address one-time-code limit, raisable in local dev only (D7)
069c8fe fix(finance): accept every online channel in the pay request; first e2e fixes (FX2)
670aa7d fix: make ci green — person API 500, profile counts, purge, licence permission (FX1)
932c964 docs: remediation plan FX in the tracker; correct inventory §10.2
945d288 wip(reports): W11.1 checkpoint — builder UI, dataset scopes, exports (suite red)
dbf4582 docs: system inventory before workflow redesign
fc60c36 fix(nidmock): remove 999-prefix restriction on NIDs
c54b8ec fix(workflow): allow empty mobile in draft creation
558b43e fix(workflow): allow empty mobile in draft creation
a0d9d56 feat(frontend): W10.2/W11.1 enforcement and reports pages
7287c24 feat(reports): W11.1 reports builder — saved definitions, builder API, exports
02c7058 fix(enforcement): W10.2 gaps resolved — dashboard accidents + suspend/cancel links
4b7fb0c feat(enforcement): W10.2 accidents to DSCC, violation history on profiles
1bb16d1 fix(enforcement): W10.1 gap fixes — error codes and notification events
1e3b22e fix(person): W9 licence requirement validation gaps
94b2748 feat(enforcement): W10.1 Rule 19 cases, evidence and fines ★
0d3c076 feat(person): W9.2 driver licence management + W9.1 gaps
eed387b feat(geo): W9.1 garage occupancy with over-capacity warning
c868779 fix(notify): W8.2 registration.suspended notification event
dd72c2c feat(fleet): W8.2 suspend registration with reason and history
89696a4 fix(docs): correct W8.2 prompt filename in TODO/STATUS
79310c5 feat(workflow): W8.1 services after registration
9afa9be Phase 7.2 Done
```

---

## 2. Changes since SYSTEM_INVENTORY.md was last refreshed

**Strictly: none.** The last commit that touches `docs/reports/SYSTEM_INVENTORY.md` is `93bfa82`, which is HEAD (2026-11-30 16:02).

That refresh did **not** re-survey §3–§5, §6.1–§6.7, §7 or §8 (`SYSTEM_INVENTORY.md:5`). Those sections date from the full survey, `dbf4582`. The 22 commits since then are what they lag behind (all dated 2026-11-30).

| Commit | Item | Files (+ / −), main areas | What it did |
| --- | --- | --- | --- |
| `945d288` | W11.1 (D1) | 38 (+4118/−324): reports, enforcement, notify, locales, docs | Checkpoint of the builder UI and exports, committed with the suite red (agreed one-time exception) |
| `932c964` | FX0 | 3 (+126/−30): TODO, STATUS, inventory | Added the FX plan; reopened W8.2–W10.2 |
| `670aa7d` | FX1 | 22 (+195/−62): person, enforcement, notify, finance, fleet | Fixed the 33 failing tests, incl. person API 500 and profile counts always 0 |
| `069c8fe` | FX2 | 12 (+87/−27): finance, e2e | Pay request accepts all online channels; first e2e fixes |
| `6d9b355` | FX2 / D7 | 10 (+47/−8): iam, config, compose, env | Per-address OTP limit, raisable in dev only |
| `7037ef0` | FX2 | 4 (+39/−22): e2e | Counter application specs follow the W5 rules |
| `0fa6fe3` | FX2 / D8 | 22 (+359/−18): iam, Keycloak realm and script, docs | Citizens sign in without TOTP (ADR-W-033); added `check-W8.1-W11.1.md` |
| `b8d05ae` | FX3-SEC | 21 (+527/−283): enforcement, finance, compliance, reports | Removed the any-invoice payment route; scoped enforcement, exports, dues |
| `0282871` | FX3-SEC / W9.2 | 16 (+505/−166): person, workflow, geo | Licences are now issued on approval; requirement checks use records |
| `63d1269` | FX3 | 10 (+221/−29): notify, enforcement | Accident and case messages are sent; the current owner is fined |
| `a23dd13` | FX3 G1 / W8.1 | 23 (+622/−200): workflow, citizen, fleet | Service requests work; new `FTR-`, `OWC-`, `DRC-` prefixes |
| `58bd532` | FX3 / W10.1, W11.1 | 13 (+563/−48): frontend | Enforcement case page; report capacity filter; change fees listed |
| `91fe43f` | FX3 G2 / W8.2 | 37 (+1337/−163): compliance, workflow, notify, registration UI | Reinstate, `REN-` numbers, renewal bill handling (`compliance 0006`) |
| `510ccdf` | FX3 G3 / W11.1 | 23 (+960/−285): reports | Correct, scoped, expiring exports; serializers |
| `2807ade` | tooling | 6 (+12/−7): Makefile, Dockerfile | Backend tests run in parallel (pytest-xdist) |
| `c1c242b` | W8.1 | 61 (+1828/−315): workflow, finance, citizen, UI | Completed services after registration (`fleet 0017`, ADR-W-035) |
| `d6f8511` | FX2 | 21 (+687/−233): e2e, fitness UI | Browser specs moved to the current flow; two screen bugs |
| `69a08a0` | tooling | 3 (+37/−5): `full-speed.sh`, Makefile, AGENTS | Test targets run in performance mode on mains |
| `efcaf0a` | W8.2 | 18 (+326/−34): compliance, profiles, docs | Renewal numbers on the owner profile; reminder window from rules |
| `db8396f` | W8 audit (W8.1) | 45 (+951/−102): workflow, iam, citizen | Re-checks at approval; request withdrawal; write scoping |
| `a4a502c` | W8 audit (W8.2) | 16 (+424/−86): compliance | Fixed false overdue; no cancel with payment in flight; job locking |
| `93bfa82` | W8 audit (docs) | 21 (+461/−260): docs | Audit report and living documents, incl. the partial inventory refresh |

Schema and infrastructure changes in this range:
- New migrations `compliance/0006_cycle_request_no.py` and `fleet/0017_registration_number_history.py`.
- Committed migrations `enforcement/0001` and `0002` were **edited**. For `0001` the `__latest__` dependencies were pinned; `TODO.md` G5-9 records the human's approval.
- `infra/keycloak/configure.sh` and `realm-dscc.json`, `docker-compose.yml`, `.env.example`, `Makefile`, `config/settings/{base,dev}.py`.

---

## 3. Quality now

`make ci` ran once, then `make e2e` once, never at the same time.

### 3.1 `make ci` — **PASSED** (exit 0)

16:15:14 → 16:36:04, **1250 s (20 min 50 s)**. Mains power, 8 threads, performance mode.

| Gate | Result |
| --- | --- |
| Stack healthy | pass |
| Hygiene (compose and prod config, pre-commit incl. gitleaks) | pass, no file rewritten |
| Lint (ruff, ruff format, mypy, eslint, prettier, tsc) | pass |
| Migrations check and `manage.py check` | no changes detected; no issues (1 silenced) |
| Backend tests | **2195 passed, 0 failed, 4 skipped**, 5 warnings; 1048.74 s |
| Backend coverage | **93.63 %** (gate 80 %) |
| Frontend tests | **647 passed, 0 failed, 0 skipped**, 102 files; 74.29 s |
| Frontend coverage | statements 70.33 %, branches 63.41 %, functions 56.97 %, lines 71.84 % |
| Frontend build | pass |

| Skips and warnings | Cause |
| --- | --- |
| 4 skips: `backend/apps/finance/tests/test_payment_contracts.py::test_adapter_contract_with_recorded_sandbox_responses[bkash, nagad, sslcommerz, rocket]` | No recorded provider sandbox responses exist (`TODO(PAYMENT-DOCS)`). Identified from the source: the run used `-q`, which does not print skip names |
| `RemovedInDjango60Warning` | `backend/apps/enforcement/migrations/0001_initial.py:262` uses `CheckConstraint(check=…)` |
| `UserWarning: Duplicate name` | A manufacturer ZIP test writes a duplicate entry on purpose |

### 3.2 `make e2e` — **FAILED** (exit 2)

16:36:50 → 16:52:47, **957 s (about 16 min)**. One worker, 1 retry configured (`frontend/playwright.config.ts`).

| Tests | Passed | Failed | Flaky | Skipped |
| --- | --- | --- | --- | --- |
| 44 | **43** | **1** (on both attempts) | 0 | 0 |

| Failure (file::test) | One-line cause |
| --- | --- |
| `frontend/e2e/citizen-apply.spec.ts:41`::`citizen: sign up, profile from NID, apply online, mock-pay, track; neutral refusal; officer sees ONLINE` | `POST /api/v1/public/citizen/signup/` returned **429** during each attempt (16:40:09 and 16:45:06); the spec then waited for a Keycloak redirect until its 300 s timeout |

**Evidence for the cause:**
- nginx and backend logs show exactly those two 429 responses.
- The throttle is 60 requests per hour per address (`backend/apps/iam/throttles.py:18-20`).
- In the hour before the first 429, nginx shows 56 non-429 `POST`s under `/api/v1/public/citizen/`: 16 from this run and 40 from earlier requests at 15:44–15:56 (by their timing, probably an earlier browser run). I did not attribute the remaining 4 of the 60.
- `frontend/e2e/README.md` describes this limit.

**How to read it:**
- This looks like an environment limit, not a product defect. I did **not** re-run (one run was asked for), so 44 of 44 is not confirmed by this discovery.
- The failure shown for attempt 1 (`browserContext.close` at `:66`) comes from the `finally` block and hides the stalled step. In the retry, the stall is at `helpers.ts:108` (`signInWithPassword`), called from the first sign-up.
- The helper does not check that sign-up succeeded (`frontend/e2e/helpers.ts:95-105`), so a 429 costs a 5-minute timeout instead of failing at once. The two timeouts are 10 of the 16 minutes.
- All four `auth-citizen` specs passed earlier in the same run.

### 3.3 What `make e2e` wrote to the dev database

Row counts, before → after:

| Table | Rows |
| --- | --- |
| `iam_user` | 207 → 223 |
| `person_person` | 240 → 260 |
| `fleet_vehicle` | 178 → 192 |
| `fleet_registration` | 27 → 30 |
| `workflow_application` | 207 → 222 |
| `finance_invoice` | 429 → 466 |
| `geo_garage` | 158 → 170 |
| `iam_role` | 35 → 36 (`zone_clerk_*` now 18) |
| `core_file` | 1,713 → 1,867 |
| `core_audit_log` | 12,335 → 13,236 |
| `core_setting` | 53 → 53 |

It also creates Keycloak logins and mail in Mailpit (not counted). The suite needs `COUNTERSIGN_SAME_OFFICER_ALLOWED` **on** in the dev database; it was already on (since 2026-11-30) and I did not change it. It must never be on for a server (`frontend/e2e/README.md`).

After both runs: all 12 containers healthy, every tracked file unchanged, HEAD and stash unchanged.

---

## 4. FX tracker: every open box in FX3, FX4 and G4–G7

**OPEN** = work remains (partly done items say what is left). **DONE-BUT-UNTICKED** = the listed work exists. **OBSOLETE** = no longer applies. Line numbers are at `93bfa82`; backend paths start at `backend/apps/`.

**Count: 34 open boxes → 33 OPEN, 1 DONE-BUT-UNTICKED, 0 OBSOLETE** (box lines in `TODO.md`: 82-86, 91-98, 166-171, 174-181, 187-190, 195-197).

### 4.1 FX3

| Box | Verdict | Evidence and what is left |
| --- | --- | --- |
| FX3-W9.1 | OPEN | No photo field in `frontend/src/features/garages/components/PlaceForm.tsx`. The race remains (`fleet/services.py:668` checks before the transaction at `:670`). The stale note "block-at-capacity setting not yet wired" is still in `TODO.md` (W9.1 section) although it is wired |
| FX3-W9.2 | OPEN (server review items done) | Done: files checked for ownership and purpose (`person/licences.py:98`), requirements read from records, so a client `nid_verified` is ignored (`:70`), unknown items refused by `choices` (`core/settings_registry.py:385-393`), expiry rule (`licences.py:121`), person-row lock (`:151`, `:261`). Left: no frontend code calls `apply-licence` or `licence-pdf`; the code still uses `DRIVER_CARD` although ADR-W-011 says it is superseded (`docs/DECISIONS.md:446-450`) |
| FX3-W10.1 ★ | OPEN | Done: list links to detail, case page with settle / forward / withdraw / evidence (`frontend/src/features/enforcement/pages/CaseDetailPage.tsx`), `enforcement/__init__.py` exists, scoped queryset (`enforcement/selectors.py:25-28`), per-user retry keys (`enforcement/idempotency.py`), any-invoice pay route gone (`enforcement/urls.py`). Left: **no screen files a case**; no record of the ★ `phase-reviewer` review |
| FX3-W10.2 | OPEN (message context done) | Done: tested in `enforcement/tests/test_messages.py:52,63`. Left: no accident screen; profiles return counts only (`fleet/profiles.py:289-290`, `person/serializers.py:139-153`) and no frontend code reads them; accident statuses copy case statuses (`enforcement/enums.py`) |
| FX3-W11.1 | **DONE-BUT-UNTICKED** | Builder UI committed (`frontend/src/features/reports/pages/`); report views have serializers (`reports/views.py:333-604`); the OpenAPI export now has 4 error types, none from report or fine views (they are `LiveView`, `HealthView`, `ApiNotFoundView`, `MockCheckoutView`); scope, export and expiry fixes under G3. **Caveats:** the procedure written under FX3 (`subphase-auditor` run) has no record for W11.1; browser and human checks are pending. I did not regenerate `schema.d.ts` to confirm it is current |

### 4.2 FX4

| Box | Verdict | Evidence and what is left |
| --- | --- | --- |
| FX4-3 | OPEN | The mock portal accepts any 10, 13 or 17 digit NID (`nidmock/records/models.py:8-11`). Only the seeded records start with 999 (`seed_records.py:30`), so the `Makefile:182` text is right about the seed |
| FX4-4 | OPEN (1 of 3 in effect) | `OWNER_INFO_CHANGE` still seeded (`finance/management/commands/seed_fees.py:114`) and active in the dev DB. REGULARISE is still the old 4-step chain (`workflow/management/commands/seed_policies.py:71`) and the API accepts it (`workflow/serializers.py:59,87`). GARAGE_LICENCE: no API choice offers it (`serializers.py:59,87`; `workflow/requests.py:55-64`), so it is refused in effect; the enum stays (`workflow/enums.py:15`) |
| FX4-5 | OPEN (part moved) | `registration.reinstated` is now emitted (`fleet/registration_services.py:132`) with a rule (`notify/defaults.py:818`). Six failure events still have no rule: `workflow/appeals.py:280`, `approvals.py:362`, `forms.py:292`, `engine.py:444`, `issuance.py:313`, `rejection.py:31`. Others are catalogued without a default. I found no recorded decision per event |
| FX4-6 | OPEN | `finance/mushak.py:438` (`refund_vat = ZERO`, `TODO(P4.3)`); `core/calendar_services.py:39` and `core/versioning.py:54` (`TODO(P3)`) |
| FX4-7 | OPEN | `select`, `dropdown-menu`, `separator`, `card`, `tooltip` in `frontend/src/shared/components/ui/` have no importer. `core/numbering.py:114` (`complaint_no`) and `:127` (`plate_serial`) have no caller. The email-code flow is still in `infra/keycloak/realm/realm-dscc.json:1708`. Stale docstrings: `workflow/plate_print.py:2-12` (print line on registration invoices) and `workflow/requests.py:1-7` ("Fees are not billed here", but `:228-230` bills) |
| FX4-8 | OPEN | `backend/templates/pdf/plate_form3.html:14` uses "Noto Sans"; it is not in `backend/static/fonts` and relies on `fonts-noto-core` from `backend/Dockerfile:12`. I found no Bangla-script check in the frontend source. D6 is ticked "accepted" but records only the question (`TODO.md:46`) |
| FX4-9 | OPEN | See §5.6 below: most listed `DATABASE.md` differences remain. `docs/API.md` has no `/enforcement/` endpoint |
| FX4-10 | OPEN (first half done) | All 18 roles' dev DB grants now equal `DEFAULT_ROLES` (`iam/registry.py:985`; compared by `manage.py shell`). Left: the `zone_clerk_*` leftovers, **17** before this `make e2e` and **18** after it (the inventory had 6), awaiting your yes. No `senior_approver` role exists |

### 4.3 G4 — garages

| Box | Verdict | Evidence and what is left |
| --- | --- | --- |
| G4-1 | OPEN | `fleet/services.py:668-669` checks outside the transaction (`:670`) with no garage lock. It runs before the "same link already exists" return (`:675-677`) and ignores `primary` |
| G4-2 | OPEN | `assign_garage` is the only writer that closes `VehicleGarage` rows. Cancel ends driver assignments only (`fleet/registration_services.py:75`). The link is created at submit (`workflow/services.py:466`); I found no code that closes it on reject or withdraw |
| G4-3 | OPEN | `photo_file_id` is a bare UUID (`geo/serializers.py:358`, `geo/place_services.py:43`); `can_access` (`core/files.py:179-239`) has no garage rule. Purge deletes `core.File` (`core/management/commands/purge_demo_data.py:156`) before garages (`:162`) although `Garage.photo_file` is a protected FK (`geo/models.py:191`). The purge failure is read from the code, not run |
| G4-4 | OPEN | `_GARAGE_KEYS` lacks `area`, `area_other_text`, `address_line` (`workflow/steps.py:628-642`), and `:603` drops other keys |
| G4-5 | OPEN | Setting is in the `licence` group (`core/settings_registry.py:93,406-409`); corrupt Bangla at `:414`. Editing: the form starts with override off (`PlaceForm.tsx`) and always sends the pin, so `geo/place_services.py:205-213` re-detects the ward and drops an override |
| G4-6 | OPEN | The `Garage` model has no approval number (`geo/models.py:166-204`) |

### 4.4 G5 — enforcement, accidents, licences

| Box | Verdict | Evidence and what is left |
| --- | --- | --- |
| G5-1 | OPEN | Amounts in `enforcement/migrations/0002_seed_offence_types.py:9-19`; corrupt R19-SIGNAL Bangla at `:17`; `ENFORCEMENT_DEFAULT_FINE` (`core/settings_registry.py:557`) is read by no other code |
| G5-2 | OPEN | `enforcement/services.py:196-208` overwrites the issued invoice and its lines. `:92-96` uses `FeeType.objects.get(code="FINE", is_active=True)`; fee rows are versioned, so a second version would make it raise |
| G5-3 | OPEN | `settle_case`, `forward_to_court`, `withdraw_case` (`services.py:239-375`) take no row lock (only `attach_evidence` does); `invoice_paid_hook` (`:395`) does not lock. Only a paid hook is registered (`enforcement/apps.py:21`) |
| G5-4 | OPEN (screen button gated) | `CaseDetailPage.tsx` wraps the button in `<Can perm="registration.suspend">`; the API still returns the link to everyone (`enforcement/serializers.py:93-110`). `cro`, `police_inspector` and `auditor` hold `page.enforcement` but not `case.manage`, which the list needs (`enforcement/views.py:45`) |
| G5-5 | OPEN | Counts only (see FX3-W10.2); inspection history is a stub (`workflow/inspection_context.py:161-164`); police dashboard has `cases.available: False` (`police/dashboard.py:168`); the API computes accident counts (`:173-182`) but `frontend/src/features/police/pages/DashboardPage.tsx:190-192` shows only the "later" text |
| G5-6 | OPEN | The only status ever written is FILED (`enforcement/services.py:491`); there is no transition route (`urls.py`) |
| G5-7 | OPEN | Licence applications have `op_zone=None` (`person/licences.py:188`); a zone-limited officer's filter is by zone or creator (`workflow/selectors.py:42-46`). `driver_summary` (`fleet/profiles.py:383-447`) has no licence history, past vehicles or cases |
| G5-8 | OPEN | No licence expiry job in the beat schedule; an old licence is expired only when a new one is issued (`person/licences.py:264-279`). The PDF route filters on stored `ACTIVE` without the date (`person/views.py:420`). No licence fee code in `finance/enums.py`. `DRIVER_CARD` and "Driver card" labels remain (`workflow/enums.py:14`, `notify/labels.py:11`) |

### 4.5 G6 and G7

| Box | Verdict | Evidence and what is left |
| --- | --- | --- |
| G6-3 | OPEN | No garage screen reads `occupied_count` or `over_capacity` (only generated types mention them); no photo or approval number field |
| G6-4 | OPEN | No frontend call to the licence endpoints |
| G6-5 | OPEN (mostly done) | Detail, evidence, settle, forward, withdraw, title column and row click exist. Left: **file a case** |
| G6-6 | OPEN | No frontend call to `/enforcement/accidents/`; no history on profiles |
| G7-1 | OPEN (partly replaced) | Still hollow: `geo/tests/test_occupancy.py:80,88` (assert factory and ORM data), `enforcement/tests/test_enforcement.py:134` (calls the selector), `:248` (proves two cases are created, not idempotency), `person/tests/test_licence.py:184` (ORM only), `enforcement/tests/test_accident.py:151,175` (counts, not history). Real API tests now exist for W10.1 scope and retry keys (`test_security.py:75,156`) and W10.2 notification (`test_messages.py:52`) |
| G7-2 | OPEN | `docs/API.md`: no enforcement endpoints; planned `/ops/accidents/` still at `:380`. `docs/RBAC.md:70,72` lists role codes `inspector` and `enforcement_officer` that are not seeded. `DATABASE.md` has only the §4.8 summary for `enf_*`. `docs/BUSINESS_RULES.md:279` says fines come from Police settings (they come from the migration) |
| G7-3 | OPEN | "Gaps: none" remains at `CHANGELOG.md:300,310,320,330` and `TODO.md:732,744,758`. `CHANGELOG.md:300` also claims garage photos were added; no photo screen exists |

---

## 5. SYSTEM_INVENTORY.md §3–§8: statements that are now wrong

`INV` = line in `docs/reports/SYSTEM_INVENTORY.md`. Backend paths start at `backend/apps/` unless they start with `backend/`, `infra/`, `frontend/` or a root file. "DB" = read-only query of the dev database before `make e2e`. "DB" values were read before `make e2e`. Row-count drift from normal dev and test use is grouped in §5.7. I checked structural claims; I did not re-verify every narrative sentence (the ER diagram in §5.5 and most column lists in §5.1 were not compared field by field).

### 5.1 §3 Work outside the prompts

| INV | Old → now | Evidence |
| --- | --- | --- |
| §3.1 (:173 on) | "223 commits total" → **246**. All 22 newer commits have a `Refs` line, but the table lacks those that name no prompt ID: `932c964`, `670aa7d`, `069c8fe`, `6d9b355`, `7037ef0`, `0fa6fe3`, `d6f8511` (FX0–FX2 plan stages), `2807ade` (`tooling`), `69a08a0` (`ADR-W-036`) | `git rev-list --count HEAD`; `git log` |
| :199 | `.12` demo: "`NEW_DEPLOY.md` (untracked), uncommitted `docker-compose.yml` port variables" → the variables are committed; `NEW_DEPLOY.md` is excluded locally | `docker-compose.yml:90,141,142,173,210`; `TODO.md:41` |
| §3.2 | Missing: dev-only OTP limit override, command `mark_citizen_logins`, `full-speed.sh`, parallel tests | `backend/config/settings/dev.py:28`; `iam/management/commands/mark_citizen_logins.py`; `Makefile:15-21` |
| :210 | W8.1 "no UI was built"; TRANSFER stays on the P3.5 path → screens exist; TRANSFER is fee → DSCC verification | `workflow/management/commands/seed_policies.py:107-160`; `TODO.md` G6-1 |
| :211 | W8.2: `REN` not built, no reinstate → both built | `compliance/cycles.py:102`; `fleet/registration_services.py:108` |
| :213 | W9.2 "BRTA licence is a free-text list item" → a fixed choice list, checked against records ("no UI" and `DRIVER_CARD` reuse are still true) | `core/settings_registry.py:385-393`; `person/licences.py:70-95` |
| :214-218 | W10 UI "is a single list page" → list and case detail page (W10.1 ★ still has no review record) | `frontend/src/apps/officer/routes.tsx` (`enforcement/:id`) |
| :219 | W11.1 "partly uncommitted; plain APIViews without serializers" → committed, with serializers | `reports/views.py:333-604` |
| :222 | FIT, OWN, DRV request numbers share counters → new requests use `FTR`, `OWC`, `DRC` | `workflow/enums.py:225-238` |

### 5.2 §4 Architecture

| INV | Old → now | Evidence |
| --- | --- | --- |
| :232 | Port variables "uncommitted: 4 new names" → committed, 5 names | `.env.example:14-18` |
| :283 | TOTP unless `mfa-exempt-e2e` → unless `mfa-exempt-e2e` **or** `citizen` | `infra/keycloak/realm/realm-dscc.json:1674,1695`; `infra/keycloak/configure.sh:135` |
| :284 | "⚠ needs a live check" of citizen OTP → fixed (ADR-W-033); the user profile no longer requires an email. Citizen specs: see §3.2 above | `infra/keycloak/configure.sh:103-150` |
| :285 | "Only `mfa-exempt-e2e`" realm role → also `citizen` | `configure.sh:135-140` |
| §4.5 (:309-333) | Beat table has 18 jobs → **19**; `reports.purge_expired_exports` (daily) is missing | `backend/config/settings/base.py:146` |
| :337 | `iam` command list lacks `mark_citizen_logins` | `iam/management/commands/` |
| §4.7 (:348) | Missing: `test-be` and `ci` run in parallel and in performance mode | `Makefile:15-21,103-104` |
| :375 | Enforcement is one page → two routes | `frontend/src/features/enforcement/pages/` |
| :376-377 | Reports "⚠ uncommitted changes" and "⚠ untracked files" → committed | `git status` |
| §4.10 | Env list lacks `OTP_MAX_PER_IP_PER_HOUR` | `.env.example:53`; `docker-compose.yml:32` |
| :419 | 439 paths, 550 operations; 683 warnings (286 unique); 41 errors (9 unique) → **442 / 553; 689 (287); 28 (4)**. By module: fleet 67→69, citizen 45→47, enforcement 13→12 | `manage.py spectacular`; error views `core/views.py:26,36,47`, `finance/payment_views.py:399` |

### 5.3 §5 Database

| INV | Old → now | Evidence |
| --- | --- | --- |
| :425 | "uncommitted changes touch services, views and serializers" → nothing is uncommitted | `git status` |
| :427 | 104 managed tables → **112** managed models in the 14 apps, plus 2 M2M and 3 views. Only one model was added since the survey, so 104 was already low | Django app registry; DB |
| :427 | 106 migrations (compliance 5, fleet 16) → **108** (compliance 6, fleet 17) | `compliance/migrations/0006_cycle_request_no.py`; `fleet/migrations/0017_registration_number_history.py` |
| :502 area | `fleet_registrationnumberhistory` is missing | `fleet/models.py:312-329` |
| :516 | `compliance_annualcycle` lacks `request_no` and the unique constraint `compliance_cycle_request_no` | `compliance/models.py:192-209` |
| :570 | `notify_event` 79 rows → 81 | DB |
| :637-638 | Live sequence keys 16 → 17 (`CNL-2026` added) | DB |
| :639-640 | "Shared counters" for FIT/OWN/DRV request numbers → separate for new requests. `REN-` is now issued | `workflow/enums.py:225-238`; `compliance/cycles.py:102` |
| :647 | `core.files.can_access` description lacks: report exports are never served by the generic file route | `core/files.py:186-189` |

### 5.4 §5.6 differences from `DATABASE.md`

| Claim | Now |
| --- | --- |
| §3 says 98 tables | **Still differs:** `DATABASE.md:9` says 98; the code has 112 managed models |
| `enf_*` tables planned as `ops_*` | **Partly fixed:** listed in `DATABASE.md:418` (§4.8); §3 still has no `enf_*` table rows |
| Police table names differ | **Partly open:** `DATABASE.md:393` still uses planned names |
| `workflow_form_purchase`; `fleet_handover` | **Still differs:** `DATABASE.md:386,404` |
| `person_driverlicence` | **Fixed:** `DATABASE.md:417` |
| `reports_report_*` and `rpt_current_ownership` missing | **Half fixed:** report tables at `:419`; the view is still absent |
| `telematics_gps_point` mentioned | **Still differs:** `DATABASE.md:18` |
| Stale enums in §3.2 | **Still stale:** `DATABASE.md:255-262` (old ApplicationState, PayChannel, Education, ScopeType, notify Channel); `DISAPPROVED` at `:378` |
| Missing columns | **Still §4 only:** `form1_file`, `education_other` (`:387`), `police_division` (`:393`), `reg_fee_reminded_on` (`:396`). `geo_garage.photo_file` is in §4.8 only (`:415`); the §3 row (`:102`) lacks it |
| Mushak constraint named `finance_mushak_fy_seq` | **Still differs:** `DATABASE.md:209`; live name `finance_mushak_payee_fy_seq` |
| webp uploads not listed | **Still differs:** `DATABASE.md:270` |
| New since the survey | `fleet_registrationnumberhistory` and `request_no` are documented (`DATABASE.md:148,160-161`) |

### 5.5 §6 Workflows

| INV | Old → now | Evidence |
| --- | --- | --- |
| :771-772 | Numbers `FIT`; `OWN / VEH / DRV` → `FTR`; `OWC / VEH / DRC` | `workflow/enums.py:225-238` |
| :773 | TRANSFER: verification officer → CRO → **SERVICE_FEE → verification_officer** (policy v2; v1 inactive) | `seed_policies.py:107-160`; DB |
| :778 | "no REN- application is ever created" → the number is issued and stored on the annual cycle (no application type maps to it) | `compliance/cycles.py:102` |
| §6.1 GARAGE_LICENCE row | "a submitted application stays … with no tasks" → no API choice can create one (policy still absent) | `workflow/serializers.py:59,87`; `requests.py:55-64` |
| :874 | 12 policies, 38 steps → **13 policies** (11 active), **40 steps** | DB |
| :876 | 8 gates → **12**, plus gates a request type always has: `REGISTRATION_LIVE`, `REQUEST_OWNER_UNCHANGED`, `TRANSFER_ALLOWED`, `NAME_PROOF_VERIFIED` | `workflow/gates.py:174-205` |
| :879 | Duplicated service-effect block in `complete_application` → removed; a driver-licence branch was added | `workflow/engine.py:804-837` |
| :906 | `registration.service_done` not catalogued → catalogued, with a default rule | `notify/catalogue.py:162`; `notify/defaults.py:368` |
| :908 | "Catalogued but without a default rule" lists 11 → also `fitness.refused`, `invoice.cancelled`, `invoice.paid`, `registration.documents_needed`, `scan.recorded` | static comparison of `notify/event_names.py` and `defaults.py` |
| :909 | `registration.reinstated` never emitted; no reinstate service → both exist | `fleet/registration_services.py:108,132` |
| :922 | TRANSFER fee 0, inactive → **500, active** | `finance/management/commands/seed_fees.py:88-91,220`; DB |
| :924 | FINE: "default `ENFORCEMENT_DEFAULT_FINE` 500" → the setting is not read; amounts come from `enf_offence_type`, and the FINE fee row is 0 | `enforcement/services.py` (`file_case`); `seed_fees.py:148-151` |
| §6.5 | Missing: with `SERVICE_DOCS_FREE`, a reprint after a service change is free | `workflow/plate_print.py:108` |
| :946 | `COUNTERSIGN_SAME_OFFICER_ALLOWED` = false → seed default false; **dev DB true since 2026-11-30** (needed by e2e) | DB; `frontend/e2e/README.md` |
| §6.6 | Missing: the inspector panel's violation history is a stub | `workflow/inspection_context.py:161-164` |
| §6.7 | Missing: a ward change re-formats the plate number, keeps the serial, records history | `fleet/models.py:312-329` |
| §6.9 (:975-999) | `registration.cancelled`, `.suspended` → also CRO and verification officer (in-app); `.reinstated` and `.service_done` rows missing; `accident.recorded` → owner, officer, CRO. Heading still says "uncommitted changes included" | `notify/defaults.py:784,801,818,905`; DB |
| :999 | 104 templates, 64 rules, 79 events → **108, 74, 81** | DB |

The 12 stages of the NEW chain in §6.2 match the code (`seed_policies.py:155-195`); I did not re-check its transition table row by row.

### 5.6 §7 Access control and §8 Settings

| INV | Old → now | Evidence |
| --- | --- | --- |
| :1022 | 125 permissions (98 ACTION) → **126 (99)**; person module 11 → 12 | `iam/registry.py`; DB |
| §7.2 table (:1030 on) | super_admin 125→**126**; dscc_admin 120→**121**; officer 35→**37**; data_entry_operator 18→**20**. The other 14 code counts match | `iam/registry.py:985`; `manage.py shell` |
| :1049 | "DB ≠ code" → **no difference** for any of the 18 roles | `manage.py shell` |
| :1026 | 6 leftover `zone_clerk_*` roles (24 roles) → **17** (35 roles) | DB |
| :1065-1066 | Citizen/staff separation lacks the `citizen` realm role and `mark_citizen_logins` | `configure.sh:135`; `iam/management/commands/mark_citizen_logins.py` |
| :1103 | "Every registry key still has its single default version" → `COUNTERSIGN_SAME_OFFICER_ALLOWED` has 2 versions (53 rows, 52 keys) | DB |
| :1162 | Its value false → **true** on the dev DB | DB |
| :1179 | `ENFORCEMENT_DEFAULT_FINE` shown as a working setting → no code reads it | `core/settings_registry.py:557` |
| :1245 | TRANSFER 0, inactive → **500, active** | DB; `seed_fees.py:88-91` |
| :1248 | FINE "per offence (default 500)" → per offence from the migration; fee row 0 | `enforcement/migrations/0002:9-19` |

Confirmed unchanged: 67 registry settings; 23 regulatory rule rows with the listed values; 17 fee types.

### 5.7 Data counts that have simply drifted (before this `make e2e`)

| INV | Old → now |
| --- | --- |
| §5.4 `core_file` | 382 → 1,713 |
| §7.6 audit rows (:1084) | 4,326 → 12,335 |
| §9 (outside the asked range), for scale | users 55 → 207; persons 52 → 240; vehicles 38 → 178; applications 58 → 207; invoices 81 → 429; garages 36 → 158 |

---

## 6. Sizes

| File | Lines |
| --- | --- |
| `TODO.md` | 1,529 |
| `CHANGELOG.md` | 1,332 |
| `docs/DECISIONS.md` | 557 |

### 6.1 ADRs

| Series | Detail sections (headings) | Range |
| --- | --- | --- |
| Original `ADR-nnn` | 23 | up to ADR-032 (some appear only in the index table) |
| Revision R `ADR-R-nnn` | 22 | up to R-023 |
| Revision W `ADR-W-nnn` | 39 | W-000 to W-038, no gap |
| **Total headings** | **84** | |
| Rows in the index table(s) that start with `ADR-` | 78 | the index and the headings do not match one to one |

W sections are not in number order in the file (W-029 down to W-019 appear before W-030).

### 6.2 `docs/prompts` (89 files, no subfolders)

| Prefix | Count | Files |
| --- | --- | --- |
| P | 41 | P0.1–P0.5, P1.1–P1.4, P2.1–P2.4, P3.1–P3.6, P4.1–P4.3, P5.1–P5.5, P6.1–P6.3, P7.1–P7.4, P8.1–P8.3, P9.1–P9.3, P10.1 |
| R | 17 | R0.1, R1.1–R1.3, R2.1–R2.3, R3.1–R3.3, R4.1, R4.2, R5.1–R5.3, R6.1, R7.1 |
| W | 28 | W0.1, W0.2, W1.1–W1.3, W2.1, W2.2, W3.1, W3.2, W4.1, W4.2, W5.1–W5.3, W6.1–W6.3, W7.1, W7.2, W8.1, W8.2, W9.1, W9.2, W10.1, W10.2, W11.1, W12.1, W12.2 |
| Other | 3 | `CLAUDE_CODE_PLAYBOOK.md`, `HOW_TO_USE.md`, `README.md` |

---

## Top 10 facts the planner must know

1. **All work from W8.1 onwards exists only on `kilocode`:** 39 commits that, by the local refs, are on no remote. `master` has no commits of its own, so a fast-forward merge is possible (FX5-3, needs your yes). There is also an unreviewed `stash@{0}` (18 files).
2. **The gate is green:** `make ci` passed (backend 2195 / 4 skipped, 93.63 %; frontend 647) in about 21 minutes. Frontend coverage is much lower than backend (lines 71.84 %, functions 56.97 %).
3. **Browser tests: 43 of 44.** The one failure hit the 60-per-hour sign-up throttle. Plan on about one full `make e2e` per hour, and treat FX5-1 ("`make e2e` green") as not yet shown by this run.
4. **FX tracker:** of 34 open boxes in FX3, FX4 and G4–G7, 33 are really open and only FX3-W11.1 is done but unticked (with its auditor step and human checks unrecorded). None is obsolete. Several open boxes are partly done (§4).
5. **The biggest block of work is missing screens and lists:** filing an enforcement case, accidents, driver licences, garage photos / occupancy / approval number, and violation history on profiles. The inspector's history panel and the police dashboard's case figures are still placeholders.
6. **Garages have integrity defects (code reading):** two assignments can pass the capacity check together, places are not freed on cancel, reject or withdraw, and a garage with a photo should make `purge_demo_data` fail. Check the last one before W12.1 demo data work.
7. **Enforcement money handling is weak:** fine amounts sit in a data migration, the Police fine setting does nothing, the issued invoice is rewritten, case status changes take no lock, there is no payment-reversal hook, and a second version of the `FINE` fee row would make the fee lookup raise.
8. **Driver licences are server only and do not expire on their own:** the PDF route serves a licence stored as ACTIVE whatever its expiry date, there is no licence fee type although ADR-W-011 says one exists, and zone-limited officers cannot see the requests.
9. **Closing W8 and merging wait on people and loose ends:** the W8.1 / W8.2 manual tests are pending; accepted decision D3 (restore the 999-only mock NID rule) is not built; D6 (Form-4 language) records a question but no answer; the two non-999 persons noted in `TODO.md` await your check (I did not re-check them); FX5-1 wants a clean tree, and `docs.zip` and this report are untracked.
10. **Trust the code over the documents:** `SYSTEM_INVENTORY.md` §3–§8 has many outdated statements (§5), `DATABASE.md` §3 is stale, "Gaps: none" lines in `CHANGELOG.md` and `TODO.md` are wrong, and several W9–W10 tests would not catch a removed rule (G7-1). A planner also has to carry large inputs: `TODO.md` 1,529 lines, `CHANGELOG.md` 1,332, 84 ADR sections, 89 prompt files.
