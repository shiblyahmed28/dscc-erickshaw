# Audit X10.3 — X0.1 to X10.2

Prompt: `docs/prompts/X10.3-full-audit.md`. This file is the resume point: one block per session.

| Block | Covers | State |
| --- | --- | --- |
| A1 | X0–X2 | **done except X0 and the browser exit checks** (2026-12-08, base `f68de38`) |
| A2 | X3 | **audited; 4 medium fixed** (2026-12-08) |
| A3 (Opus) | X4–X5 | **audited; 1 medium fixed** (2026-12-09) |
| A4 | X6–X7 | **audited; 1 high and 3 medium fixed** (2026-12-09) |
| A5 | X8–X9, H1 | **audited; 2 high and 4 medium fixed** (2026-12-09) |
| A6 (Opus) | X10.1–X10.2, browser walk, `make ci`, `make e2e` twice | **done** (2026-12-09): its medium fixed with A2; 13 workflow specs; `make ci` green; `make e2e` 76 passed twice in a row |

## Block A1 (X0–X2)

Method: one read-only `subphase-auditor` per sub-phase for X1.1–X2.6 (no tests); fixes made in the code with regression tests and the touched apps' tests run. **Not done:** X0 (the check was declined in the session) and the browser exit checks of X0–X2 (block A6 walks the workflows).

No high finding. Medium findings:

| # | Sub-phase | Finding | Result |
| --- | --- | --- | --- |
| 1 | X1.2 | Approval and issue ignored a suspended, cancelled or ended garage licence | fixed |
| 2 | X2.2 | Unverified account link opened a chassis by buyer NID | fixed (ADR-X95) |
| 3 | X2.6 | Hub not told when a licence ended | fixed |
| 4 | X2.6 | Driver card (also licensed garage and charging point) counted twice | fixed |
| 5 | X2.3 | Zone-scoped staff could not see or pay fees without a vehicle | fixed |
| 6 | X2.3 | Paper receipt number reusable | fixed (ADR-X96) |
| 7 | X2.3 | Money taken in the zone of the revenue page, not of the counter right | fixed |
| 8 | X2.4 | Blue Book missed new dues, reversals, refunds, overdue years | fixed |
| 9 | X2.4 | Driver or garage changed on the vehicle page not shown | fixed (ADR-X94) |
| 10 | X2.5 | SMS always started "DSCC:" | fixed |
| 11 | X2.5 | Homepage and page titles name the city | deferred to X10.8 (the human) |
| 12 | X2.1 | NID reached the address from several search boxes | fixed |

Fixes are in the commit with footer `Refs: X10.3`. Low findings: TODO.md "New from X10.3 block A1". Remaining risk: those lows; the manual tests; no browser run in this block.

Also found after the block (X8.2, medium, **fixed**): neither Compose file passed the SMS or one-time-code variables on, nor `SMS_ALLOW_MOCK` to production.

## Block A2 (X3)

Audited with one `subphase-auditor` per sub-phase (findings recorded in TODO.md, commit `4131935`); fixed 2026-12-08. No high finding.

| # | Sub-phase | Finding | Result |
| --- | --- | --- | --- |
| 1 | X3.2 | A reversed or refunded application or renewal fee did not stop the licence | fixed: issue and renewal refuse, application flagged `APP_FEE_REVERSED` |
| 2 | X3.5 | `SETTINGS_ANY` lacked the driving, chassis and refund settings rights | fixed (also block A6) |
| 3 | X3.1 | Renewing an expired licence whose subject holds a new one gave a 500 | fixed: 409 |
| 4 | X3.3 | A negative reading passed a max-only limit | fixed |

Regression tests: `workflow/tests/test_x103_audit_a2.py`, `OfficerLayout.test.tsx`, `PermissionMatrix.test.tsx`. Deviation: a reversed application fee flags the application instead of sending it back to APP_FEE_DUE (no such transition). Lows: TODO.md block A2 (open).

## Blocks A3, A4 and A5 (X4–X9, H1)

Audited 2026-12-08 (findings in TODO.md, commits `ef6892a`, `7383ecb`, `18055f0`); fixed 2026-12-09 in one commit after one `make ci`.

| # | Block | Sub-phase | Finding | Result |
| --- | --- | --- | --- | --- |
| 1 | A3 | X5.4 | Unverified buyer counted as a wrong guess; could freeze their own chassis | fixed |
| 2 | A4 | X7 (high) | Per-NID limits ignored the ticks; CHARGING never counted | fixed |
| 3 | A4 | X7 | An expired place still counted; renewal refused at the limit | fixed |
| 4 | A4 | X7 | Garage and charging licences had no ward | fixed |
| 5 | A4 | X6 | A live learner permit did not count under DRIVING | fixed |
| 6 | A5 | X8.1 | Revenue reports offered invoice states (always 0.00) | fixed |
| 7 | A5 | X8.2 | `sms-test` reported PENDING as a refusal | fixed |
| 8 | A5 | X8.2 | The provider cut the set-password link | fixed |
| 9 | A5 | H1 (high) | Production `/assets/` 404 for the apps' bundles | fixed, live nginx test |
| 10 | A5 | H1 (high) | Front-proxy example could not work (HTTP redirect drops the prefix) | doc fixed, blocker 7; unproven until the VM |
| 11 | A5 | H1 | Language switch duplicated the homepage content | fixed, e2e count check |

Regression tests: `citizen/tests/test_x22_chassis_claim.py`, `garage/tests/test_x103_audit_a4.py`, `driving/tests/test_x103_audit_a4.py`, `reports/tests/test_x103_audit_a5.py`, `notify/tests/test_x103_audit_a5.py`, `infra/nginx/test.sh`, `frontend/e2e/homepage.spec.ts`. Lows: TODO.md (open). Remaining: block A6 (the 13 workflow specs, `make ci`, `make e2e` twice).

## Block A6 (X10.1–X10.2, the browser walk)

The 13 workflows of the prompt §5 each have a spec that ends on an outcome; the map is
`frontend/e2e/workflows/README.md`. Existing X9.1 specs were reused; the gaps were filled
(commits `013fc8e`, `6c39a58`):

| # | Workflow | Spec | Added in A6 |
| --- | --- | --- | --- |
| 1 | Online application to handover | `citizen-apply.spec.ts` | step 11: booking → issuance → Blue Book and card PDFs → handover code → COLLECTED |
| 3 | Services after registration | `workflows/registration-services.spec.ts` | new |
| 4, 8 | Cases by QR, reversal reopens | `enforcement-qr.spec.ts`, `driving-exam.spec.ts` | licence case, payment reversed, FILED again |
| 7 | Model approval, quota increase | `manufacturer.spec.ts` | increase decided (+10), second model approved |
| 9 | Garage and charging licence | `garage.spec.ts` | charging point, two checklists, two licences, picker hides a non-live garage |
| 10 | SMS log | `notifications.spec.ts` | the owner's SMS SENT, on the log page |
| 13 | Homepage to application | `workflows/homepage-to-application.spec.ts` | new |
| 2, 5, 6, 11, 12 | — | existing specs | unchanged |

**Findings:** no bug in the application code. Test-setup findings: (1) a manual walk's active
manufacturer committee made `manufacturer.spec.ts` skip itself, so workflows 6 and 7 were silently
not proven; the walk committee was retired with its open round cancelled (the human's decision,
2026-12-09), and the spec now also steps aside for an active MODEL committee; (2) a development
database without a card signatory cannot print a card: the spec borrows the signatory for the run
and puts it back.

**Deviations:** workflow 9 proves "expiry hides it" with a suspension (the nightly expiry cannot be
caused from a browser; the expiry itself is `apps/geo/tests/test_x73_licensing.py`
`test_the_picker_hides_an_expired_garage`); workflow 4 follows the licence profile's "File case"
link (the licence QR's target) because the API gives the QR only as an image.

**Runs (2026-12-09, tested commit `6c39a58`; the commit after it changes documents only):**

| Check | Result |
| --- | --- |
| `make migrate && make seed` | no migration to apply; every seed 0 created (idempotent) |
| `make ci` | green: backend 3681 passed, 4 skipped (26 min 35 s), coverage 93.61 %; frontend 137 files, 860 passed; lint, hygiene, migrations, generated docs, homepage check and build ok |
| `make e2e` run 1 | **76 passed**, 0 failed, 0 skipped, 0 flaky (11.1 min) |
| `make e2e` run 2 (straight after) | **76 passed**, 0 failed, 0 skipped, 0 flaky (11.8 min) |

Test counts before → after X10.3: backend 3590 → 3681 passed; frontend 843 → 860; e2e 74 → 76
tests (the 13 workflows now proven, several specs extended in place).

**Manual walk (prompt §9, workflows 1, 6, 8, 9):** for the human, following `MANUALS.md`; result
in TODO.md. The two e2e runs drive the same four workflows in a real browser.

## Remaining risk and deferrals (the whole audit)

- **X0 not re-audited** (the check was declined in block A1's session); X0 was audited in
  `docs/reports/audit-phase-X0.md`.
- **Low findings of every block stay open** in TODO.md (blocks A1–A6); none is a security or money
  defect.
- **Deferred:** the city name on the homepage and page titles (X10.8, the human); the front-proxy
  setup (H1 #2) is unproven until the VM (X10.6).
- **Not reachable from a browser:** the nightly garage expiry (backend test instead); decoding the
  licence QR image (its target link is followed instead).
- **Dev data:** `COUNTERSIGN_SAME_OFFICER_ALLOWED` and `DEMO_ANY_INSPECTION_DATE` are on in the dev
  database (never on a server; TODO.md "Remove or switch off before go-live").
