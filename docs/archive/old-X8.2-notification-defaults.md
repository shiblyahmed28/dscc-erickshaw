# X8.2 — Notification defaults and SMS readiness

> Revision X · X8 Reports and notifications · Depends on: X8.1 · Next: X9.1

## 1. Goal

Apply the channel policy of `REVISION_X.md` §9 to every event without overwriting texts that administrators edited, and make SMS ready for the real Bulk SMS provider.

## 2. Read first

1. `CONTEXT_CLAUDE.md` (system map and the latest handoff entry), `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, the current part of `TODO.md`
2. `docs/REVISION_X.md` (source of truth for every X prompt; wins over `REVISION_W.md`, older docs and older prompts)
3. `docs/reports/DISCOVERY-1-state.md` and `docs/reports/DISCOVERY-2-code.md` (facts with file:line as of 30 Nov 2026; re-check a line before relying on it)
4. Discovery-2 §J
5. `notify/catalogue.py`, `notify/defaults.py`

## 3. Scope

**In:**

- Every event: IN_APP + EMAIL + PUSH (push pending); SMS for the key events list.
- Idempotent command `apply_notification_defaults` that adds missing channels/texts and never changes a row an admin edited (edited flag or hash).
- SMS: numbers normalised to +8801XXXXXXXXX; sender name setting `SMS_SENDER_ID`; Bangla length check (warn above 1 unicode part, block above `SMS_MAX_PARTS` 3); no payment links.
- Provider interface stays mock; document what the real provider needs (I2).

**Out:**

- Real SMS provider (I2).

## 4. Decisions

None beyond `docs/REVISION_X.md`.

## 5. Rules for this work

- Work on `master` only; no branches. Reuse existing code (workflow engine, settings registry, fee table, numbering, PDF engine, notify catalogue, file store, permission registry, components) instead of writing parallel versions.
- Every fee, limit, quota, validity, pass mark, deadline and time window comes from master settings, the fee table or the rules tables, never hard-coded. Money is `Decimal`. Master settings are admin-only (`REVISION_X.md` §3).
- **No masking** (`REVISION_X.md` §3): show NID, mobile, email and address in full to staff everywhere. Secrets (passwords, one-time codes, tokens, keys) stay hidden. NIDs stay encrypted at rest and never go into URLs, logs of query strings or cache keys. Citizens see only their own records, and every refusal to a citizen is neutral (never reveals whether a person, chassis or record exists, or its status).
- Every new permission, setting, fee code, document type, notification event, role grant and menu item is registered completely (registry + seed + migration where needed + the count tests that guard them), with a `module` attribute (X3.5 onward).
- All UI strings in Bangla and English. Sample and test data are invented but realistic (NIDs of 10/13/17 digits, Bangla names, `01XXXXXXXXX` mobiles); never real people.
- Every write is audited; every query is scoped (organisation + zone/division, or own records for citizens). Use row locks (`select_for_update`) for limits, quotas, slots and numbers.
- New tables and columns via reversible migrations. Data is demo data; no back-fill unless stated.
- Never weaken or delete a test or check to make it pass. Stop and ask only for: a decision `REVISION_X.md` and this prompt do not settle, a secret, anything destructive (dropping volumes or databases, deleting user data), checks red after 3 honest attempts, a new dependency.
- Anything you notice outside this sub-phase goes under **Follow-ups** in `TODO.md`, not into the code.
- Only one Claude account works at a time. End the session with `/handoff` (it writes the `CONTEXT_CLAUDE.md` entry, commits and pushes).

## 6. Steps

1. Policy table.
2. Command.
3. SMS normalisation and checks.
4. Tests.

## 7. Done when

1. Every catalogue event has the channels of the policy; edited texts untouched.

## 8. Tests to write

- Command idempotent; edited row kept.
- Normalisation cases.
- Length check.

## 9. Verify

```bash
make migrate
make test-be && make test-fe
make lint
make ci
```

## 10. Manual test (the human does this; record results in TODO.md and CHANGELOG.md)

1. Edit one SMS text, run the command, check it is unchanged.

## 11. Update docs

- `TODO.md`: tick this sub-phase; under it add **Gaps**, **Bugs found/fixed/open** and **Manual tests (result)**.
- `CHANGELOG.md`: entry `[X8.2]` with Added / Changed / Removed / Fixed / **Gaps** / **Manual tests**.
- `STATUS.md`: per `AGENTS.md` §10b (Now, next sub-phase `X9.1`, progress `Revision X: 34/36`).
- `CONTEXT_CLAUDE.md`: update the system map if modules, apps, roles, settings groups or flows changed (the handoff entry is written by `/handoff`).
- Any doc whose facts changed: `DATABASE.md`, `docs/API.md`, `docs/RBAC.md`, `docs/BUSINESS_RULES.md`, `docs/UI_GUIDE.md`, `docs/SECURITY.md`, `docs/DECISIONS.md` (an `ADR-X…` entry for every decision you had to make), `ABOUT.md` (configurable items), `docs/reports/SYSTEM_INVENTORY.md`.

## 12. Commit

Commit on `master` only after Verify is green; conventional messages; footer `Refs: X8.2`. Push `master`. Then run `/handoff`.

## 13. Report

CLAUDE.md format, starting with ✅ Completed / ➡️ Next sub-phase / 📋 Next to-do / ⚠️ Needs you; real command outputs; the manual-test checklist; gaps and bugs; `Revision X: 34/36`.
