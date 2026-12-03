# Older handoff entries (moved unchanged from CONTEXT_CLAUDE.md)

### 2026-12-01 19:09 — account unknown (env unset) — X2.1 independent review done
- State: independent ★ review of X2.1 done (fresh session, `phase-reviewer`, no tests run): PASS WITH FIXES, 0 high, 2 medium, 8 low. The human said **no fixing now**: every finding is in TODO.md Follow-ups → "New in Revision X". Nothing half built.
- Last commit: `89c9738` chore(handoff): X2.1 done
- Changed: TODO.md (review findings, current-sub-phase line), STATUS.md, this entry. No code.
- Next: `/clear`, `/catchup`, then ask the human the rule-19 question below, then `/subphase X2.2`.
- Open questions: **rule 19 / ADR-X24 (8)**: may a citizen see the full NID of a driver staff entered on their counter application? Recommended: no (open sealed NIDs only in blocks the citizen typed). Staff-receipt permission (X2.3). Manual tests pending.
- Traps: `/person/persons|owners|drivers/?q=` still accepts a full NID (lands in access logs and the TanStack cache key) and `test_x21_urls.py`'s docstring claims a refusal no test checks. X2.2 touches `WizardVehiclesView` and the driver steps: settle the low `owner_nid` item and the rule-19 item there.

### 2026-12-01 18:55 — account unknown (env unset) — X2.1 done (★ review due)
- State: X2.1 built, committed and pushed; nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (4 medium), all fixed. The **independent review in a fresh session is still due** (ADR-X20) before X2.2.
- Last commit: `dbc9da8` feat(security): no masking anywhere for staff; NIDs sealed at rest
- Changed: full NID/mobile/email/address for staff everywhere; `pii.plain_nid`, `pii.seal`/`unseal` (`nid_sealed` in audit rows, form_data summaries, Blue Book snapshots); `audit.SECRET_KEYS` (secrets-only audit); reveal endpoint and `person.view_full_nid`/`view_mobile` gone (128 permissions); `NidValue` replaces `MaskedNid`; migrations iam 0015/0016, fleet 0020. ADR-X24. `make ci` (2385 / 656) and e2e 44/44 green.
- Next: `/clear`, `/model opus`, `/catchup`, then run the independent `phase-reviewer` on the X2.1 commit (Refs: X2.1); then `/subphase X2.2`.
- Open questions: staff-receipt permission (X2.3); manual tests all pending (X2.1: profile/Blue Book/export full NID; audit after a password reset shows no secret).
- Traps: never put a plain NID in stored JSON: seal it. Persons are city-wide, so every `page.owners`/`page.drivers` holder (police too) now sees every full NID. Old Blue Book snapshots and audit rows keep their masked values.

### 2026-12-01 17:48 — account unknown (env unset) — phase X1 closed
- State: X1 closed and audited; tags `phase-X1`, `phase-W-closed`, `phase-X1-audited` pushed. Nothing half built.
- Last commit: `75737b7` chore: close phase X1
- Changed: trackers only (phase entry in CHANGELOG, STATUS, TODO; permission count 130 in the map). Test results reused from `cc5d144` (backend 2373 / frontend 657 / e2e 44/44).
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X2.1` (★: independent review before X2.2).
- Open questions: the staff-receipt permission (TODO "New from the X1 audit"); DSCC REGULARISE papers; Police fine amounts. Manual tests all pending. Before X2.4: decide `stash@{0}` (TODO, X0.1).
- Traps: X2.1 removes masking: rules 2 and 17 change then; read `AGENTS.md` §5 and ADR-X01/X12 first.

### 2026-12-01 17:45 — account unknown (env unset) — audit X1 done
- State: Phase X1 audited (pass with deferred items), committed, tagged `phase-X1-audited`, pushed. Nothing half built. `/phase-done X1` still not run.
- Last commit: `a28138f` docs: Phase X1 audit report
- Changed: **a citizen could mark their own request fee as paid** (predated X1; fixed in portal, request service and finance); garage gaps (no `start` in assign-garage, vehicle page APPROVED only, shared-vehicle places, new-garage validation, citizen neutrality); duplicate new-driver NID; repeat fine follows; enforcement page needs `case.manage`/`case.view`; alert wording; API generator; stale docs. ADR-X23. `make ci` green (2373 / 657), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, `/phase-done X1`; then `/subphase X2.1` (★, Opus).
- Open questions: should a staff user need counter-payment + payee permission to file a request with a receipt number? (recommended yes; TODO "New from the X1 audit"). DSCC: REGULARISE papers. Police: fine amounts.
- Traps: never edit files while `make ci` runs (hygiene fails). A browser step that assigns a garage from the vehicle page must approve it first.

### 2026-12-01 15:03 — account unknown (env unset) — X1.5 done
- State: X1.5 built, checked, committed and pushed. Nothing half built. All five X1 sub-phases are done; the phase is not yet closed. Not ★; `subphase-auditor` ×3 (W8.1, W8.2, W11.1) + self-review.
- Last commit: `356574c` fix: X1.5
- Changed: portal-transfer NID leak fixed; eight other audit bugs; RBAC/API/DATABASE sections generated (`make docs-gen`, `check-docs` in `make ci`); case/accident reports follow their APIs (ADR-X22); stale docs corrected; W8/W11 manual-test lists and audit follow-ups in TODO. `make ci` green (2354 / 656), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, then `/phase-done X1` (tags `phase-X1`, `phase-W-closed`); after it X2.1 (★, Opus).
- Open questions: DSCC to confirm the REGULARISE papers; Police to confirm fine amounts.
- Traps: after changing a permission, role, route, model or choice run `make docs-gen`, or `make ci` fails at `check-docs`.

### 2026-12-01 14:21 — account unknown (env unset) — X1.4 done
- State: X1.4 (loose ends) built, checked, committed and pushed. Nothing half built. Not ★; self-reviewed.
- Last commit: `f5d6384` fix: X1.4
- Changed: `OWNER_INFO_CHANGE` fee retired; REGULARISE on the NEW chain with required `vehicle_proof`; rules for six failure events; `zone_clerk_*` removed (`iam 0014`, users → `data_entry_operator`; `counter_operator` does not exist); inspection photo 500; refund VAT rounding and Mushak `refund_vat`; Form-3 Latin subset font; e2e fails fast on any sign-up refusal; dead code and `TODO(P3)` removed. ADR-X21. Dev DB migrated, `seed_policies` and `seed_templates` run. `make ci` green (2334 / 656), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, then `/subphase X1.5` (Sonnet); after it `/phase-done X1`.
- Open questions: DSCC to confirm the REGULARISE papers; Police to confirm fine amounts.
- Traps: a browser step that expects a refusal must use a plain click, not `clickSignupButton`. Workflow tests only bill payment stages after `seed_fees` (else they are SKIPPED, NEW too).

### 2026-12-01 12:55 — account unknown (env unset) — X1.3 review done
- State: independent review of X1.3 done, findings fixed, committed and pushed. Nothing half built. Run from the session that built X1.3 (not cleared); the reviewer agent started without that history.
- Last commit: `0fe952c` fix(enforcement): X1.3 review findings
- Changed: refunds of an overpayment no longer count as money given back (finance `record_payout` and enforcement `_net_paid`); VAT-flag test; offence services check `settings.police.enforcement`; ASCII offence codes; filing re-checks the offence under the lock; suspension links only an open case; cases report and case notifications use the application's zone. `make ci` green (2308 / 655), `make e2e` 44/44.
- Next: `/clear`, `/model sonnet`, `/catchup`, then `/subphase X1.4`.
- Open questions: Police to confirm the seeded fine amounts.
- Traps: an OVERPAYMENT payment is SUCCESS but not in `paid_total`; anything summing refunds against `paid_total` must exclude its refunds.

### 2026-12-01 12:21 — account A — X1.3 done
- State: X1.3 (enforcement money, ★) built, checked, committed and pushed. Nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (1 high, 3 medium fixed or recorded). The independent ★ review in a fresh session is still due before X1.4 (ADR-X14).
- Last commit: `ac48a57` feat(enforcement): X1.3
- Changed: `enf_offence_fine` versions (Police settings page `/settings/offences`), repeat fine (`ENF_REPEAT_WINDOW_DAYS`), invoice built once (`create_invoice(unit_amounts, vat_off)`), invoice→case locks, reversal and new refunded hook re-open a case (`enforcement.case_reopened`), manual-cancel guard on fine invoices, `case.view` + `registration.suspend_for_case` (130 permissions), case_officer lost `settings.police.enforcement`. Migrations enforcement 0004–0006, finance 0017, iam 0013 applied to the dev DB; seed_offences/permissions/roles run. `make ci` green (2303 / 655), `make e2e` 44/44. ADR-X19.
- Next: `/clear`, `/catchup`, then review X1.3: `phase-reviewer` on `git log --grep "Refs: X1.3"`, fix high/medium, commit with footer `Refs: X1.3 review`. Then `/subphase X1.4` (Sonnet).
- Open questions: Police to confirm fine amounts (seeded defaults are not from the Gazette). Gaps under X1.3 in `TODO.md`.
- Traps: business-rule errors are HTTP 422, not 400. A fine invoice must never carry the application (application flows would cancel it). `make_driver` returns the person (`.driver_profile` for the profile). Test functions with annotations are type-checked: narrow `fine_invoice` before use.

### 2026-12-01 11:01 — account A — X1.2 done
- State: X1.2 (garage integrity) built, checked, committed and pushed. Nothing half built. Not ★; self-reviewed.
- Last commit: `df2026f` fix(garage): X1.2
- Changed: capacity lock; places freed when an application ends; APPROVED gate at final approval and issuance; pickers offer approved garages with room; photo check and purge; area fields kept; manual ward kept; setting group "garage" (128 permissions). Migrations core 0012/0013, fleet 0019, geo 0007 applied to the dev database; permissions and roles reseeded; sample garages approved. `make ci` green (2267 / 652), `make e2e` 44/44.
- Next: `/clear`, switch to Opus, `/catchup`, then `/subphase X1.3` (★: needs an independent review before X1.4).
- Open questions: none. Gaps under X1.2 in `TODO.md` (no photo upload screen; `cro` cannot approve a typed garage).
- Traps: a typed garage is PENDING, so tests that approve use `approve_garage` (workflow test factories) or `approveGarage` (e2e helpers). Run `make lint` before `make ci`. A text appended to a .md file must not end in a blank line.

### 2026-12-01 09:07 — account A — X1.1 review done
- State: independent review of X1.1 done and its findings fixed, committed and pushed. Nothing half built. The review ran on account A in a session that had built X1.1 (not cleared); the reviewer agent started without that history.
- Last commit: `8d8e0c7` fix(security): X1.1 review findings
- Changed: the missing `drivers` key fix now really works; citizen chassis search needs the whole number; neutral refusals for portal driver change and citizen vehicle picks; no duplicate-vehicle data to citizens; `CITIZEN_NID_TRY_RATE` (ADR-X17); Compose passes the four rates; wizard zone count uses the allowlist. `make ci` green (2245 / 650), `make e2e` 44/44. Containers were recreated.
- Next: `/clear`, `/catchup`, then `/subphase X1.2` (Sonnet; not ★).
- Open questions: none new. Low follow-ups under "New from X1.1" in `TODO.md`.
- Traps: a test that saves an empty value first cannot prove "kept"; give it real data. `ruff --fix` removes fixture imports that lack `# noqa: F401`.

### 2026-12-01 02:48 — account A — X1.1 done
- State: X1.1 built, verified and pushed. Nothing half built, nothing uncommitted. The ★ review in a fresh session is still required before X1.2 (ADR-X14); the in-session reviewer passed it with fixes, all high and medium fixed.
- Last commit: `a0085f5` fix(security): X1.1 — neutral citizen refusals, own-vehicle check, pending models, per-NID allowlist
- Changed: S1–S3 fixed; `LIMIT_COUNTED_TYPES` allowlist (per-NID limit and zone quota); API throttles (`API_RATE_USER/ANON`, `CITIZEN_STEP_RATE`, ADR-X16); permission `model.review` (127); settings `CITIZEN_NEUTRAL_REFUSAL_TEXT_BN/EN` (69); `fleet 0018`. `make ci` green (2227 / 648), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, then review X1.1: run the `phase-reviewer` agent on `git log --grep "Refs: X1.1"`, fix high/medium, commit with footer `Refs: X1.1 review` (also when nothing was found). Then `/subphase X1.2` (Sonnet).
- Open questions: none new. Follow-ups "New from X1.1" in `TODO.md` (citizen vehicle-step chassis hints wait for X2.2).
- Traps: the default API throttles now apply to every DRF view without its own; exempt a public or polled view explicitly. A fixed test NID can collide with `fake_nid` under parallel runs: generate NIDs.

### 2026-12-01 00:18 — account A — Faster checking (ADR-X15)
- State: testing rules committed. **Code change written, not run, not committed** (the human asked for no tests): `backend/apps/notify/guard.py`, `backend/apps/notify/tests/test_notify.py`, `backend/config/settings/base.py`, `frontend/e2e/helpers.ts`, `frontend/e2e/auth-citizen.spec.ts`, `frontend/e2e/README.md`, `README.md`, `docs/SECURITY.md`. They exist only on this laptop; these uncommitted files are expected.
- Last commit: `8043b20` before the rules commit
- Next: when the human allows tests: `docker compose exec backend python -m pytest apps/notify/tests/test_notify.py -q -p no:cacheprovider`, then `make ci` (code change) and, as the browser test setup changed, `make e2e`; commit; restart `worker`; then `/subphase X1.1`.
- Open questions: whether to verify now or together with X1.1.
- Traps: `/subphase` needs a clean tree. The running `worker` still has the old e-mail cap until restarted.

### 2026-12-01 00:10 — account A — Audit X0 finished
- State: X0 built, closed (`phase-X0`) and audited (`phase-X0-audited`): pass with deferred items. Nothing half built, nothing uncommitted. Account "A" is what the human said (`DSCC_AGENT_ACCOUNT` is not set).
- Last commit: `8689327` docs: Phase X0 audit report
- Changed: audit fixes (see `docs/reports/audit-phase-X0.md`); ADR-X12 (no masking, no exception), ADR-X13 (8 pytest workers), ADR-X14 (all phases on account A). `make e2e` 44 of 44.
- Next: `/clear`, `/catchup`, then `/subphase X1.1` on Opus. After it: `/clear` and review X1.1 with the `phase-reviewer` agent (footer `Refs: X1.1 review`) before X1.2.
- Open questions: the three `stash@{0}` changes with no X prompt (decide before X2.4).
- Traps: the daily e-mail cap also counts Mailpit (mail queued until 00:01). Code still masks until X2.1. Only the exact `git push origin master` and `git push origin --tags` are auto-allowed.

### 2026-11-30 23:09 — account unknown — Phase X0 closed, audit in progress
- State: X0 closed (tag `phase-X0`) with one exit check pending: `/catchup` from both accounts. `/audit-phase X0` is half done: fixes committed (`5b4f5c4`, `make ci` green); its full `make e2e` rerun is queued for 00:04 in this session. `docs/reports/audit-phase-X0.md` is **uncommitted, on this laptop only**.
- Last commit: `d0c34ff` chore: close phase X0
- Changed: audit fixes (instructions, push rule: only exact `git push origin master` / `--tags` auto-allowed; ADR-X12 no masking with no exception; false statements; restored TODO items); phase records.
- Next: in the same session, finish the audit after the rerun (report, `STATUS.md`, tag `phase-X0-audited`). If that session is gone: `/catchup`, run `make e2e`, then finish the report. After that `/subphase X1.1` on Opus (★: account B reviews it).
- Open questions: the three `stash@{0}` changes with no X prompt (decide before X2.4).
- Traps: the daily e-mail cap also counts Mailpit (queued until 00:01; `notifications.spec.ts` fails). Code still masks until X2.1: do not remove or add masking before it. `DSCC_AGENT_ACCOUNT` was not set in this session.

### 2026-11-30 22:15 — account unknown — X0.3
- State: X0.3 done, committed and pushed. Nothing half built. Phase X0 is built (3/3) but not closed. Manual tests of X0.1–X0.3 are pending.
- Last commit: `4e26670` docs: Revision X rules, ADR-X01 to X10, old prompts removed
- Changed: `AGENTS.md` rules (2, 17, 19–23), ADR-X01…X10, 64 prompts removed (tag `pre-X`), old playbooks in `docs/archive/`, links and false 999 statements fixed, masking statements marked _(until X2.1)_. `make ci` green (2195 / 4 skipped, frontend 647); no application code changed; `make e2e` not run.
- Next: `/catchup`, then `/phase-done X0`; then `/subphase X1.1` on Opus (★: account B reviews it before X1.2).
- Open questions: for X2.1, what stays hidden outside staff screens (public receipt page, a driver's NID shown to a citizen); the two `stash@{0}` items with no X prompt (decide before X2.4).
- Traps: code still masks until X2.1: do not remove or extend masking before that. The officer sign-in error seen during a stack restart (about 21:52) has not been confirmed fixed by the human. `DSCC_AGENT_ACCOUNT` was not set in this session. The containers now run from the current folder.

### 2026-11-30 21:50 — account unknown — X0.2
- State: X0.1 and X0.2 done, committed and pushed. Nothing half built. Both manual tests are pending (`TODO.md`).
- Last commit: `11e5a7f` docs: shared memory for two accounts; X-aware commands
- Changed: one branch `master` (tag `pre-X`). X0.2: this file, `/handoff`, `/catchup`, X-aware commands and agents, short `TODO.md` and `STATUS.md` (originals in `docs/archive/`), force-push forms denied in `.claude/settings.json`, ADR-X-001. `make lint` green; `make ci` last ran in X0.1 (green); no application code has changed since.
- Next: `/catchup`, then `/subphase X0.3`
- Open questions: the two `stash@{0}` items with no X prompt (payment revenue cards, missing-photo guard on the card): decide before X2.4. Open FX lines are not yet assigned to X sub-phases.
- Traps: the containers were last seen started from the old folder `dscc-erickshaw-kilocode` (run `make up` here before a reboot or Docker restart). `DSCC_AGENT_ACCOUNT` was not set in this session (`~/.claude-acc2`). `stash@{0}` exists only on this laptop. During X0.1 a commit made outside the session picked up temporary test files: do not commit while tests run.

### 2026-12-01 20:55 — account unknown (env unset) — X2.2 done
- State: X2.2 built, checked, committed. Nothing half built. Not ★ (self-review). The human decided rule 19: ADR-X24 (8) stands (citizens may see the NID of staff-entered drivers).
- Last commit: `d029ad0` feat(registration): driver optional, chassis and garage only picked, silent chassis claim
- Changed: no typed chassis or garage (counter and online), driver optional, `POST /citizen/chassis/` (number + sale code or buyer NID, one neutral answer, claim token, `CHASSIS_LOOKUP_RATE`), officer chassis status, pickers show free places, Blue Book "চালক নেই", `owner_nid` needs `page.owners`/`page.drivers`. ADR-X25. No migration. `make ci` (2402 / 660) and e2e 44/44 green.
- Next: `/clear`, `/catchup`, decide the staff-receipt permission (TODO "New from the X1 audit"), then `/subphase X2.3` (Sonnet).
- Open questions: staff-receipt permission (X2.3); `stash@{0}` before X2.4; manual tests pending (X2.2: online without a driver, Blue Book "চালক নেই"; wrong sale code three times, same message).
- Traps: in a session started before the docker group change use `sg docker -c '…'` for docker and make. A citizen can claim only a chassis with a sale record: set it with `sale_code` / `buyer_nid` on the chassis API (X5.4 builds the manufacturer screen). Tests: `vehicle_new(model, claim_user=user)` for an online pick; `zone_garage(zone, garage=…)` picks an approved garage. A typed (legacy) vehicle is built in tests with `make_legacy_manual`.
