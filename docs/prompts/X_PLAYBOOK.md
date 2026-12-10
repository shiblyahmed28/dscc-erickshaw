# Revision X playbook — running the 36 sub-phases with two Claude accounts

This is the manual for **you**. Claude Code reads the repository by itself; you start one sub-phase at a time. Source of truth: `docs/REVISION_X.md`. Index: `docs/prompts/X_README.md`.

## Part A — One-time setup

1. Unpack the pack into the repository root on branch `kilocode` (see `README_X.md`) and keep your `.claude/` folder as it is.
2. Aliases in `~/.bashrc` (one GitHub account for both):
   ```bash
   alias claude='DSCC_AGENT_ACCOUNT=A BROWSER=google-chrome command claude'
   alias claude2='DSCC_AGENT_ACCOUNT=B BROWSER=firefox CLAUDE_CONFIG_DIR=$HOME/.claude-account-b command claude'
   ```
   Adjust to how you already defined them; the only new part is `DSCC_AGENT_ACCOUNT`.
3. Local `.env` for e2e runs: `OTP_MAX_PER_IP_PER_HOUR=200`. Never commit `.env`.
4. Run X0.1 and X0.2 with the kickoff messages in `README_X.md` (the commands learn X IDs in X0.2). From X0.3 on, use the routine below.

## Part B — Routine

**Account A (builder)** for every sub-phase:
```
/clear
/model opus        (only when Part C says Opus)
/catchup
/subphase next
```
When it reports ✅, do the Manual test of the prompt, tell it the result (or `Fix: <what you saw>`), then `/handoff`.

**Account B (reviewer)** after every ★ sub-phase, before A starts the next one:
```
/clear
/catchup
Review sub-phase <ID> independently. Run the phase-reviewer agent on the commit(s)
with footer "Refs: <ID>" (git log --grep "Refs: <ID>"), against the prompt file,
docs/REVISION_X.md and AGENTS.md. Fix high and medium findings with regression
tests, run the Verify commands, commit with footer "Refs: <ID> review", then /handoff.
```
**End of a phase** (account B): `/phase-done X<n>` → `/clear` → `/audit-phase X<n>` → `/handoff`.

Never run both accounts at the same time. Every session starts with `/catchup` (pulls and reads the handoff log) and ends with `/handoff` (commits and pushes).

> **From 2026-12-01 (ADR-X20; this wins over Part A, Part B and Part C):** both accounts are the human's own, and either one does everything. Read "Account A", "Account B", "builder" and "reviewer" as roles of a session, not of an account. The ★ reviews and phase audits stay required: run them in a fresh session (`/clear`, or the other account) with the read-only review agents. One session at a time.

> **Checks (ADR-X15):** the "commands you can run yourself" boxes and each prompt's Verify follow `AGENTS.md` §10a "Which checks to run": `make ci` already contains the tests and lint, and documents-only changes need neither `make ci` nor `make e2e`.

## Part C — Sub-phases

**Execution order:** X0.1 → X0.2 → X0.3 → X1.1 → X1.2 → X1.3 → X1.4 → X1.5 → X2.1 → X2.2 → X2.3 → X2.4 → X2.5 → X2.6 → X3.1 → X3.2 → X3.3 → X3.4 → X3.5 → X4.1 → X4.2 → X5.1 → X5.2 → X5.3 → X5.4 → X5.5 → X6.1 → X6.2 → X6.3 → X7.1 → X7.2 → X7.3 → X8.1 → X8.2 → **XR (review blocks XR-0 … XR-6)** → X9.1 → **X9.3 → X9.4** → X9.2. → (Revision X10, after tag `revision-X`) X10.1 → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7 → (close X10: independent review of X10.1, `/phase-done X10`, `/audit-phase X10`) → X14 → X12.1 → X12.2 → X12.3 → X12.4 → X12.5 → X12.6 → X12.7 → X13.1 → X13.2 → X13.3 → X13.4 → X13.5 → optional X10.8 → optional X15.1 → X15.2 → X15.3 → optional X11. (Order of 2026-12-10, `docs/prompts/NEXT_ORDER.md`.) The mobile app (Phase M, `mobileapp/`) takes turns with these on `master` (TODO.md "Order of X10 and the mobile app").

★ = an independent review (from X10 on, the Model row says which model; for X12–X15 the independent review is at the end of the phase, ADR-X38).

### Phase X0 Housekeeping and shared memory

#### 1. X0.1 — Merge kilocode into master and clean the repository

| | |
| --- | --- |
| Prompt file | `docs/prompts/X0.1-merge-and-clean.md` |
| Model | Sonnet |
| Needs done | — (start with the kickoff message in `README_X.md`) |
| Extra instruction | You start on branch kilocode; fast-forward only. Never force or reset. |
| Say no to | Rebasing, force-pushing, clearing all stashes, code changes. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X0.1`. Commit footer `Refs: X0.1`.

#### 2. X0.2 — Shared memory for two Claude accounts, commands that know X, smaller TODO and STATUS

| | |
| --- | --- |
| Prompt file | `docs/prompts/X0.2-shared-memory-two-accounts.md` |
| Model | Sonnet |
| Needs done | X0.1 |
| Extra instruction | Edit the .claude files in place; archives must be identical to the originals. |
| Say no to | Application code; overwriting commands with new files that lose P/R/W handling. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X0.2`. Commit footer `Refs: X0.2`.

#### 3. X0.3 — Revision X rules in AGENTS and docs, remove old prompts

| | |
| --- | --- |
| Prompt file | `docs/prompts/X0.3-revision-x-rules-cleanup.md` |
| Model | Sonnet |
| Needs done | X0.2 |
| Extra instruction | Grep for links before deleting or moving any file. |
| Say no to | Code changes; deleting W0.1–W8.2 or W11.1 prompts. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X0.3`. Commit footer `Refs: X0.3`.

### Phase X1 Stabilise

#### 4. X1.1 — Security holes S1–S3, per-NID counting, missing driver key, gender ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X1.1-security-and-counting.md` |
| Model | Opus |
| Needs done | X0.3 |
| Extra instruction | Write the failing tests first for S1, S2, S3 and the counting defect. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X1.1`. Commit footer `Refs: X1.1`.

#### 5. X1.2 — Garage integrity: capacity lock, freed places, purge, dropped fields, approval gate

| | |
| --- | --- |
| Prompt file | `docs/prompts/X1.2-garage-integrity.md` |
| Model | Sonnet |
| Needs done | X1.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X1.2`. Commit footer `Refs: X1.2`.

#### 6. X1.3 — Enforcement money: offence master, fine invoices, reversal, locks ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X1.3-enforcement-money.md` |
| Model | Opus |
| Needs done | X1.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X1.3`. Commit footer `Refs: X1.3`.

#### 7. X1.4 — Loose ends: retired types, REGULARISE chain, dead code, small bugs

| | |
| --- | --- |
| Prompt file | `docs/prompts/X1.4-loose-ends.md` |
| Model | Sonnet |
| Needs done | X1.3 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X1.4`. Commit footer `Refs: X1.4`.

#### 8. X1.5 — Close W8 and W11, make the documents true

| | |
| --- | --- |
| Prompt file | `docs/prompts/X1.5-close-w8-w11-docs-true.md` |
| Model | Sonnet |
| Needs done | X1.4 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X1.5`. Commit footer `Refs: X1.5`.

### Phase X2 Agreed changes and foundations

#### 9. X2.1 — No masking anywhere ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X2.1-no-masking.md` |
| Model | Opus |
| Needs done | X1.5 |
| Extra instruction | Build the full checklist from Discovery-2 §B1 before changing code. |
| Say no to | Masking anything 'just in case'; removing secret redaction. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X2.1`. Commit footer `Refs: X2.1`.

#### 10. X2.2 — Registration: driver optional, no manual chassis or garage, silent chassis lookup

| | |
| --- | --- |
| Prompt file | `docs/prompts/X2.2-registration-changes.md` |
| Model | Sonnet |
| Needs done | X2.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X2.2`. Commit footer `Refs: X2.2`.

#### 11. X2.3 — Counter payments from the application screen

| | |
| --- | --- |
| Prompt file | `docs/prompts/X2.3-counter-payments.md` |
| Model | Sonnet |
| Needs done | X2.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X2.3`. Commit footer `Refs: X2.3`.

#### 12. X2.4 — Blue Book in Bangla with cases and fines

| | |
| --- | --- |
| Prompt file | `docs/prompts/X2.4-blue-book-bangla.md` |
| Model | Sonnet |
| Needs done | X2.3 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X2.4`. Commit footer `Refs: X2.4`.

#### 13. X2.5 — City identity settings

| | |
| --- | --- |
| Prompt file | `docs/prompts/X2.5-city-identity.md` |
| Model | Sonnet |
| Needs done | X2.4 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X2.5`. Commit footer `Refs: X2.5`.

#### 14. X2.6 — Per-NID limits, national hub (mock) and the mock NID portal ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X2.6-nid-limits-hub-nid-portal.md` |
| Model | Opus |
| Needs done | X2.5 |
| Extra instruction | Only NID hashes and counts go to the hub; check the payload in a test. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X2.6`. Commit footer `Refs: X2.6`.

### Phase X3 Shared licensing engine

#### 15. X3.1 — Licence core: one licence record for all modules ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X3.1-licence-core.md` |
| Model | Opus |
| Needs done | X2.6 |
| Extra instruction | This record is used by every module; keep it generic. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X3.1`. Commit footer `Refs: X3.1`.

#### 16. X3.2 — Licence applications on the workflow engine ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X3.2-licence-applications.md` |
| Model | Opus |
| Needs done | X3.1 |
| Extra instruction | Do not change the registration state words; add neutral ones for licence types. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X3.2`. Commit footer `Refs: X3.2`.

#### 17. X3.3 — Appointments and scored checklists ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X3.3-appointments-checklists.md` |
| Model | Opus |
| Needs done | X3.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X3.3`. Commit footer `Refs: X3.3`.

#### 18. X3.4 — Committees: members, votes, chair decision, minutes ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X3.4-committees.md` |
| Model | Opus |
| Needs done | X3.3 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X3.4`. Commit footer `Refs: X3.4`.

#### 19. X3.5 — Modules in the menu, settings and roles

| | |
| --- | --- |
| Prompt file | `docs/prompts/X3.5-modules-menu-settings.md` |
| Model | Sonnet |
| Needs done | X3.4 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X3.5`. Commit footer `Refs: X3.5`.

### Phase X4 Traffic enforcement

#### 20. X4.1 — Traffic cases and fines: filing, payer rules, citizen page ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X4.1-cases-and-fines.md` |
| Model | Opus |
| Needs done | X3.5 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X4.1`. Commit footer `Refs: X4.1`.

#### 21. X4.2 — Accidents and enforcement records on profiles and reports

| | |
| --- | --- |
| Prompt file | `docs/prompts/X4.2-accidents-and-records.md` |
| Model | Sonnet |
| Needs done | X4.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X4.2`. Commit footer `Refs: X4.2`.

### Phase X5 Manufacturer licence and model approval

#### 22. X5.1 — Manufacturer licence application (company, documents, first model) ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X5.1-manufacturer-application.md` |
| Model | Opus |
| Needs done | X4.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X5.1`. Commit footer `Refs: X5.1`.

#### 23. X5.2 — Manufacturer: committee, factory visit, licence and account ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X5.2-manufacturer-committee-licence.md` |
| Model | Opus |
| Needs done | X5.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X5.2`. Commit footer `Refs: X5.2`.

#### 24. X5.3 — Manufacturer renewal, more models, quota

| | |
| --- | --- |
| Prompt file | `docs/prompts/X5.3-renewal-models-quota.md` |
| Model | Sonnet |
| Needs done | X5.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X5.3`. Commit footer `Refs: X5.3`.

#### 25. X5.4 — Chassis protection: quota, components, sale code, silent check, freeze ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X5.4-chassis-protection.md` |
| Model | Opus |
| Needs done | X5.3 |
| Extra instruction | Store only hashes of sale codes; identical responses for every citizen failure. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X5.4`. Commit footer `Refs: X5.4`.

#### 26. X5.5 — Manufacturer reports

| | |
| --- | --- |
| Prompt file | `docs/prompts/X5.5-manufacturer-reports.md` |
| Model | Sonnet |
| Needs done | X5.4 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X5.5`. Commit footer `Refs: X5.5`.

### Phase X6 Driving licence

#### 27. X6.1 — Driving licence: application, verification, learner permit ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X6.1-driving-application-learner.md` |
| Model | Opus |
| Needs done | X5.5 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X6.1`. Commit footer `Refs: X6.1`.

#### 28. X6.2 — Driving exam: slots, scores, retakes

| | |
| --- | --- |
| Prompt file | `docs/prompts/X6.2-driving-exam.md` |
| Model | Sonnet |
| Needs done | X6.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X6.2`. Commit footer `Refs: X6.2`.

#### 29. X6.3 — Driving licence issue and lifecycle; retire the driver card

| | |
| --- | --- |
| Prompt file | `docs/prompts/X6.3-driving-licence-lifecycle.md` |
| Model | Sonnet |
| Needs done | X6.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X6.3`. Commit footer `Refs: X6.3`.

### Phase X7 Garage and charging licence

#### 30. X7.1 — Garage and charging point licence: application and verification

| | |
| --- | --- |
| Prompt file | `docs/prompts/X7.1-garage-charging-application.md` |
| Model | Sonnet |
| Needs done | X6.3 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X7.1`. Commit footer `Refs: X7.1`.

#### 31. X7.2 — Garage and charging: site visit, CRO decision, licences

| | |
| --- | --- |
| Prompt file | `docs/prompts/X7.2-garage-site-visit-licence.md` |
| Model | Sonnet |
| Needs done | X7.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X7.2`. Commit footer `Refs: X7.2`.

#### 32. X7.3 — Garage licences in registration and the map

| | |
| --- | --- |
| Prompt file | `docs/prompts/X7.3-garage-registration-integration.md` |
| Model | Sonnet |
| Needs done | X7.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X7.3`. Commit footer `Refs: X7.3`.

### Phase X8 Reports and notifications

#### 33. X8.1 — Pre-built reports (13) and exports

| | |
| --- | --- |
| Prompt file | `docs/prompts/X8.1-prebuilt-reports.md` |
| Model | Sonnet |
| Needs done | X7.3 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X8.1`. Commit footer `Refs: X8.1`.

#### 34. X8.2 — Notification defaults and SMS readiness

| | |
| --- | --- |
| Prompt file | `docs/prompts/X8.2-notification-defaults.md` |
| Model | Sonnet |
| Needs done | X8.1 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X8.2`. Commit footer `Refs: X8.2`.

### Phase X9 Final check and documents

#### XR. Review blocks XR-0 … XR-6 (not counted in the 36)

| | |
| --- | --- |
| Prompt file | `docs/prompts/XR-review-puku-work.md` (one block per session; §3 lists the blocks) |
| Model | Sonnet; Opus for X6.1 in XR-2 |
| Needs done | X8.2, H1 (and `puku` merged into `master`, done 2026-12-07, tag `pre-review`) |
| Extra instruction | Ticks and reports are claims, not evidence; fixes come with regression tests. Run with `/subphase XR-<n>`. |
| Say no to | Trusting a green claim; weakening tests; building what a later sub-phase owns. |
| You check | The block's report `docs/reports/review-XR-<n>.md`. |
| Independent review | It is the review |

Commit footer `Refs: <ID> review` (XR-0: `Refs: X9.1`).

#### 35. X9.1 — End-to-end check of every module ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X9.1-end-to-end.md` |
| Model | Opus |
| Needs done | X8.2 |
| Extra instruction | Fix bugs with unit tests; do not skip or loosen specs. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — account B runs `phase-reviewer` on the commit (Part B) |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X9.1`. Commit footer `Refs: X9.1`.

#### 37. X9.3 — Citizen account management (officer side) ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/X9.3-citizen-account-management.md` |
| Model | Sonnet (independent review in a fresh session) |
| Needs done | X9.1 |
| Extra instruction | Keycloak and the database must never disagree; temporary password shown once, never stored or logged. |
| Say no to | Deleting or merging accounts; managing staff accounts from this page; masking. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Yes — a fresh session runs `phase-reviewer` on the commits `Refs: X9.3` |

In Messages 1–5 use `X9.3`. Commit footer `Refs: X9.3`.

#### 38. X9.4 — Citizens see the status of every application and what to do next

| | |
| --- | --- |
| Prompt file | `docs/prompts/X9.4-citizen-status-next-steps.md` |
| Model | Sonnet |
| Needs done | X9.3 |
| Extra instruction | One `next_action` function from the workflow state; no status lists in the UI. |
| Say no to | Changing workflow policies; new steps. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

In Messages 1–5 use `X9.4`. Commit footer `Refs: X9.4`.

#### 36. X9.2 — Starter data, manuals and final documents

| | |
| --- | --- |
| Prompt file | `docs/prompts/X9.2-starter-data-manuals-docs.md` |
| Model | Sonnet |
| Needs done | X9.4 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded values; masking; revealing data to citizens; skipping tests. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make migrate
make test-be && make test-fe
make lint
make e2e
make ci
```

In Messages 1–5 use `X9.2`. Commit footer `Refs: X9.2`.

#### 39. X10.1 — Roles and permissions: custom roles, zones, menu visibility, RBAC test ★

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.1-rbac-roles-zones.md` |
| Model | Sonnet (Opus if budget) |
| Needs done | X9.2 |
| Extra instruction | Follow docs/REVISION_X.md; reuse existing code; register every permission completely (hard rule 23). |
| Say no to | Hard-coded role checks; masking; skipping the endpoint-walk test. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Independent review (fresh session, at the end of the phase, ADR-X38) |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.1`. Commit footer `Refs: X10.1`.

#### 40. X10.2 — All ports from `.env`; nidmock on port 8030 with a new look

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.2-ports-nidmock.md` |
| Model | Sonnet |
| Needs done | X10.1 |
| Extra instruction | Every port from `.env`; change nothing else in the realm. |
| Say no to | A hard-coded port; a CPU or memory limit on a container. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.2`. Commit footer `Refs: X10.2`.

#### 41. X10.3 — Full audit X0.1–X10.2, browser walk, all tests green (blocks A1–A6, one session each)

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.3-full-audit.md` |
| Model | Sonnet; Opus for blocks A3 and A6 |
| Needs done | X10.2 |
| Extra instruction | Run one block per session; the report file is the resume point. |
| Say no to | Weakening a test; skipping a block. |
| You check | Do the Manual test section of the prompt. |
| Independent review | It is the review |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.3`. Commit footer `Refs: X10.3`.

#### 42. X10.4 — Demo data container (`--profile demo`); roles and admins always seeded

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.4-demo-seed-profile.md` |
| Model | Sonnet |
| Needs done | X10.3 |
| Extra instruction | Records are created the real way through the workflow services; no demo data without the profile. |
| Say no to | Demo data in the base stack; real people; printing credentials. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.4`. Commit footer `Refs: X10.4`.

#### 43. X10.5 — Help chatbot without an AI model

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.5-rule-chatbot.md` |
| Model | Sonnet (or a free model + Sonnet check) |
| Needs done | X10.4 |
| Extra instruction | Rules, question bank and the system's own data only; citizens see only their own records. |
| Say no to | Any AI model; revealing whether a record exists to a citizen. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.5`. Commit footer `Refs: X10.5`.

#### 44. X10.6 — VM deployment guide for spectrumbd.net (the human deploys)

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.6-vm-deployment-guide.md` |
| Model | Sonnet |
| Needs done | X10.5 |
| Extra instruction | The AI writes the guide and the config files only; never log in to the VM. |
| Say no to | Logging in to the VM; putting a secret in the guide. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review; the human follows the guide |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.6`. Commit footer `Refs: X10.6`.

#### 45. X10.7 — Real SMS and OTP test from the laptop

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.7-real-sms-otp-test.md` |
| Model | Sonnet |
| Needs done | X10.6 (or X10.4) |
| Extra instruction | The human types the SMS key into `.env`; never paste it in the chat. |
| Say no to | Reading or quoting the key; weakening the OTP rules. |
| You check | Do the Manual test section of the prompt. |
| Independent review | The human's live checks |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.7`. Commit footer `Refs: X10.7`.

### Phase X14 Assistant limits

#### 46. X14 — Assistant limits: citizens see only their own data, officers get the full view

| | |
| --- | --- |
| Prompt file | `docs/prompts/X14-assistant-scope.md` |
| Model | Opus |
| Needs done | X10.5, X10.7; phase X10 closed |
| Extra instruction | Two endpoints, no shared intent list; an officer's access equals their portal access. |
| Say no to | Looking anyone up from an identifier in a citizen's message; data an officer cannot see in the portal. |
| You check | The Manual test section (a citizen asks about another NID; zone-3 and super admin lookups). |
| Independent review | ★ in-session `phase-reviewer`, then the independent review in a fresh session (`Refs: X14`; a one-sub-phase phase) |

```bash
# commands you can run yourself
make ci
make e2e
```

In Messages 1–5 use `X14`. Commit footer `Refs: X14`.

### Phase X12 Three UI styles and the Appearance editor

#### 47. X12.1 — Style framework: three styles, switch, defaults, tokens, fonts

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.1 |
| Model | Sonnet |
| Needs done | X14 (order; the prompt itself needs only X10.6) |
| Extra instruction | Classic stays pixel-identical; layouts come in X12.3. |
| Say no to | Changing an existing test; a hard-coded colour; Google Fonts at runtime. |
| You check | `?ui=poth` and `?ui=nothi`; the admin default; the user choice in a second browser. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.1`. Commit footer `Refs: X12.1`.

#### 48. X12.2 — Appearance editor in Master settings

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.2 |
| Model | Sonnet |
| Needs done | X12.1 |
| Extra instruction | The server validates every CSS value and enforces the contrast gate. |
| Say no to | Custom CSS, font uploads, free text reaching CSS. |
| You check | Recolour poth, publish, check a second browser; try a low-contrast colour. |
| Independent review | ★ in-session `phase-reviewer`; the independent review in a fresh session at the end of phase X12 (`Refs: X12.2`) |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.2`. Commit footer `Refs: X12.2`.

#### 49. X12.3 — Shells for nothi and poth

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.3 |
| Model | Sonnet |
| Needs done | X12.2 |
| Extra instruction | The same menu items per role in all three styles. |
| Say no to | Changing the classic layouts or the menu's permissions. |
| You check | Every portal at 1440, 1024, 768 and 360 px. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.3`. Commit footer `Refs: X12.3`.

#### 50. X12.4 — Nothi officer screens

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.4 |
| Model | Sonnet |
| Needs done | X12.3 |
| Extra instruction | Follow `docs/mockups/system-ui-mockup.html`; the same data and actions. |
| Say no to | Business logic changes or new actions. |
| You check | Process one application end to end in nothi. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.4`. Commit footer `Refs: X12.4`.

#### 51. X12.5 — Poth officer screens

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.5 |
| Model | Opus |
| Needs done | X12.4 |
| Extra instruction | Follow `docs/mockups/poth-ui-mockup.html` screens 1–3; shortcuts never act while typing. |
| Say no to | Actions or permissions that differ from classic. |
| You check | The dashboard and the split inbox with the keyboard. |
| Independent review | ★ in-session `phase-reviewer`; the independent review in a fresh session at the end of phase X12 (`Refs: X12.5`) |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.5`. Commit footer `Refs: X12.5`.

#### 52. X12.6 — Citizen portal and homepage in nothi and poth

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.6 |
| Model | Sonnet |
| Needs done | X12.5 |
| Extra instruction | Compress `docs/images/erickshaw.png` to a WebP of about 150 KB; the homepage stays static. |
| Say no to | Bundling the 6 MB original; a framework on the homepage. |
| You check | Citizen home and homepage on a phone in both styles. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.6`. Commit footer `Refs: X12.6`.

#### 53. X12.7 — All styles end to end, print, docs, audit

| | |
| --- | --- |
| Prompt file | `docs/prompts/X12-ui-three-styles.md` — shared part §0 and section X12.7 |
| Model | Sonnet |
| Needs done | X12.6 |
| Extra instruction | All three style suites green twice, then `/phase-done X12` and `/audit-phase X12`. |
| Say no to | Weakening a test to hide a style failure. |
| You check | The Manual test of section X12.7. |
| Independent review | The phase audit |

```bash
# commands you can run yourself
make ci
make e2e
make e2e-style STYLE=nothi
make e2e-style STYLE=poth
```

In Messages 1–5 use `X12.7`. Commit footer `Refs: X12.7`.

### Phase X13 Smart plates and chassis chips

#### 54. X13.1 — Tag security core: keys, registry, verification, simulator

| | |
| --- | --- |
| Prompt file | `docs/prompts/X13-secure-plates-and-chassis-chips.md` — shared part §0 and section X13.1 |
| Model | Opus |
| Needs done | X12.7 (or current master if the human postpones X12) |
| Extra instruction | Test keys only (AN12196 vectors); follow the NXP application notes. |
| Say no to | A real key in code, logs, tests or chat; home-made AES. |
| You check | Good and bad taps with `manage.py tag_sim`. |
| Independent review | ★ in-session `phase-reviewer`; the independent review in a fresh session at the end of phase X13 (`Refs: X13.1`) |

```bash
# commands you can run yourself
make ci
make e2e
```

In Messages 1–5 use `X13.1`. Commit footer `Refs: X13.1`.

#### 55. X13.2 — Chassis chips: issue, install, verify at inspection

| | |
| --- | --- |
| Prompt file | `docs/prompts/X13-secure-plates-and-chassis-chips.md` — shared part §0 and section X13.2 |
| Model | Opus |
| Needs done | X13.1 |
| Extra instruction | Reuse the X5.4 quota and freeze. |
| Say no to | Telling a citizen why a chip check failed. |
| You check | The simulator run: a pass, then a swapped chip that fails and freezes. |
| Independent review | ★ in-session `phase-reviewer`; the independent review in a fresh session at the end of phase X13 (`Refs: X13.2`) |

```bash
# commands you can run yourself
make ci
make e2e
```

In Messages 1–5 use `X13.2`. Commit footer `Refs: X13.2`.

#### 56. X13.3 — Smart plates: production, binding, three-way check

| | |
| --- | --- |
| Prompt file | `docs/prompts/X13-secure-plates-and-chassis-chips.md` — shared part §0 and section X13.3 |
| Model | Sonnet |
| Needs done | X13.2 |
| Extra instruction | The handover needs the three-way check for a smart plate. |
| Say no to | Skipping the gate for a new plate. |
| You check | Bind a plate, then try a swapped one with the simulator. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
make e2e
```

In Messages 1–5 use `X13.3`. Commit footer `Refs: X13.3`.

#### 57. X13.4 — UHF reader gateway and checkpoints

| | |
| --- | --- |
| Prompt file | `docs/prompts/X13-secure-plates-and-chassis-chips.md` — shared part §0 and section X13.4 |
| Model | Sonnet |
| Needs done | X13.3 |
| Extra instruction | One HMAC credential per reader; a vendor-neutral adapter. |
| Say no to | An unauthenticated read clearing a mismatch. |
| You check | Replay reads with `manage.py reader_sim`. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
make e2e
```

In Messages 1–5 use `X13.4`. Commit footer `Refs: X13.4`.

#### 58. X13.5 — Reports, alerts, manuals, end to end

| | |
| --- | --- |
| Prompt file | `docs/prompts/X13-secure-plates-and-chassis-chips.md` — shared part §0 and section X13.5 |
| Model | Sonnet |
| Needs done | X13.4 |
| Extra instruction | Then `/phase-done X13` and `/audit-phase X13`. |
| Say no to | Claiming a hardware test without real chips. |
| You check | The manuals; the hardware acceptance test if chips have arrived. |
| Independent review | The phase audit |

```bash
# commands you can run yourself
make ci
make e2e
```

In Messages 1–5 use `X13.5`. Commit footer `Refs: X13.5`.

### Optional: Homepage management (X10.8)

#### 59. X10.8 — Homepage redesign and Homepage management (optional)

| | |
| --- | --- |
| Prompt file | `docs/prompts/X10.8-homepage-redesign.md` |
| Model | Sonnet |
| Needs done | X12 (all sub-phases); run it after X13 |
| Extra instruction | The look comes from X12.6 and every public page renders in all three styles; `homepage-mockup.html` gives classic's content and page list. Keep H1's technical base (static, no framework, no third-party host). |
| Say no to | A framework or a build step on the homepage. |
| You check | Do the Manual test section of the prompt. |
| Independent review | Self-review and the human's look on a phone |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X10.8`. Commit footer `Refs: X10.8`.

### Phase X15 Local AI model for officers (optional)

#### 60. X15.1 — Inference service and model bake-off

| | |
| --- | --- |
| Prompt file | `docs/prompts/X15-local-ai-officer-assistant.md` — shared part §0 and section X15.1 |
| Model | Sonnet |
| Needs done | X14 |
| Extra instruction | Only under the compose profile `ai`; model files are never committed. |
| Say no to | Publishing the model's port; choosing a model from blog benchmarks. |
| You check | Read the bake-off report and pick the model. |
| Independent review | Self-review |

```bash
# commands you can run yourself
make ci
```

In Messages 1–5 use `X15.1`. Commit footer `Refs: X15.1`.

#### 61. X15.2 — Officer AI engine with read-only tools

| | |
| --- | --- |
| Prompt file | `docs/prompts/X15-local-ai-officer-assistant.md` — shared part §0 and section X15.2 |
| Model | Opus |
| Needs done | X15.1 |
| Extra instruction | The model only calls read-only tools over the existing selectors. |
| Say no to | Database access or SQL for the model; a citizen token reaching it. |
| You check | Real questions in Bangla and English, compared with the portal. |
| Independent review | ★ in-session `phase-reviewer`; the independent review in a fresh session at the end of phase X15 (`Refs: X15.2`) |

```bash
# commands you can run yourself
make ci
```

In Messages 1–5 use `X15.2`. Commit footer `Refs: X15.2`.

#### 62. X15.3 — Evaluation, safety and production sizing

| | |
| --- | --- |
| Prompt file | `docs/prompts/X15-local-ai-officer-assistant.md` — shared part §0 and section X15.3 |
| Model | Sonnet |
| Needs done | X15.2 |
| Extra instruction | The engine stays `rule` unless the gate passes (≥ 85 % correct, 0 scope violations). |
| Say no to | Lowering the gate. |
| You check | 20 real officer questions; decide whether to switch to `llm`. |
| Independent review | `/audit-phase X15` |

```bash
# commands you can run yourself
make ci
```

In Messages 1–5 use `X15.3`. Commit footer `Refs: X15.3`.

### Optional, last: final review (X11)

#### 63. X11 — Final review: all tests, every workflow in the browser, all TODO items (optional; blocks F0–F6)

| | |
| --- | --- |
| Prompt file | `docs/prompts/X11-final-review.md` |
| Model | Sonnet; Opus for block F2 |
| Needs done | Everything else that will be built: X10.7, X14, X12, X13, optionally X10.8 and X15, and the mobile app |
| Extra instruction | One block per session; the report file is the resume point; it also walks the X12–X15 workflows (§3, 15–18); block F6 includes the mobile app if it exists. |
| Say no to | Weakening a test; closing an item without the human's decision. |
| You check | Do the Manual test section of the prompt. |
| Independent review | It is the review |

```bash
# commands you can run yourself
make test-be && make test-fe
make lint
make ci
```

In Messages 1–5 use `X11`. Commit footer `Refs: X11`.

## Part D — Phase exit checks (used by `/phase-done`)

### X0 Housekeeping and shared memory

- [ ] Only `puku` exists as the working branch locally and on GitHub; tag `pre-X` pushed.
- [ ] `CONTEXT_CLAUDE.md`, `/handoff`, `/catchup` work from both accounts.
- [ ] Old prompts removed with reasons; AGENTS rules match REVISION_X §3.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X0` pushed.

### X1 Stabilise

- [ ] S1–S3 fixed with regression tests; counting allowlist in place.
- [ ] Garage G4 items closed; fines versioned with reversal hook.
- [ ] W8 and W11 ticked; API, RBAC, DATABASE, BUSINESS_RULES true. Tag `phase-W-closed` as well.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X1` pushed.

### X2 Agreed changes and foundations

- [ ] No masking anywhere; secrets still hidden.
- [ ] Driver optional; no manual chassis or garage; silent chassis lookup.
- [ ] Counter payments from the application screen; Blue Book Bangla; city settings; per-NID limits with hub.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X2` pushed.

### X3 Shared licensing engine

- [ ] Licence record, applications, appointments, checklists and committees each proven by a test application.
- [ ] Menu, settings and roles grouped by module.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X3` pushed.

### X4 Traffic enforcement

- [ ] Vehicle and licence cases bill the right payer; citizens pay fines; history on every profile and the Blue Book.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X4` pushed.

### X5 Manufacturer licence and model approval

- [ ] A manufacturer goes from application to portal login; models and quota; chassis sale codes; freeze and alert; reports.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X5` pushed.

### X6 Driving licence

- [ ] A driver goes from application to licence with exam rules; renewal; QR to file a case; driver card retired.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X6` pushed.

### X7 Garage and charging licence

- [ ] Garage and charging licences issued from one application; pickers show only licensed garages.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X7` pushed.

### X8 Reports and notifications

- [ ] 13 reports with exports and consistent revenue; notification policy applied without overwriting edits.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X8` pushed.

### X9 Final check and documents

- [ ] `make ci` and `make e2e` green twice; starter data; manuals; tag `revision-X`.
- [ ] Citizen accounts manageable with Keycloak and the database in step (X9.3); every application type shows a tracker and a next step (X9.4).
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X9` pushed.

### X10 Hardening, demo data, deployment

- [ ] A custom role with zones controls menus, pages and API; Reviewer merged into Officer; endpoint-walk test green.
- [ ] Every port from `.env`; nidmock on its own port.
- [ ] X10.3 audit report complete; `make ci` green; `make e2e` green twice.
- [ ] Base stack seeds roles and admins; `--profile demo` adds the demo data.
- [ ] Chatbot answers in Bangla and English and gives the citizen's next steps.
- [ ] Deployment guide rehearsed locally; the human deployed on the VM.
- [ ] Real SMS and OTP checked on the laptop and on the VM.
- [ ] Tag `phase-X10` pushed.

### X12 Three UI styles and the Appearance editor

- [ ] classic, nothi and poth switch by the admin default, the user's choice and `?ui=`; classic is unchanged.
- [ ] An admin recolours a style and publishes it; a low-contrast choice is refused by the server.
- [ ] `make e2e` and both style suites green twice in a row; menus match per role in all styles.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X12` pushed.

### X13 Smart plates and chassis chips

- [ ] With the simulator: chip install, an inspection pass, a swapped chip that fails and freezes the chassis.
- [ ] The plate's three-way check gates the handover; each mismatch alerts; a reader read raises a watch event.
- [ ] No real key in the repository, logs or fixtures; the simulator is refused in production unless enabled.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X13` pushed.

### X14 Assistant limits

- [ ] The citizen red-team suite (60 cases or more) gets only the neutral answer or the caller's own data.
- [ ] Officer lookups follow role and zone and are audited; each portal calls its own endpoint.
- [ ] The independent ★ review is done (`Refs: X14 review`).
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X14` pushed.

### X15 Local AI model for officers (optional)

- [ ] The base stack runs unchanged without the `ai` profile; the bake-off report holds measured numbers.
- [ ] The evaluation gate passes (≥ 85 % correct, 0 scope violations) or the engine stays `rule`.
- [ ] The rule engine answers when the model is down or slow; a citizen token cannot reach the model.
- [ ] `make ci` green; TODO and STATUS updated; CONTEXT_CLAUDE system map current.
- [ ] Tag `phase-X15` pushed.

## Part E — Recovery messages

- **Session died mid-sub-phase:** `/catchup`, then `Continue sub-phase <ID> from STATUS "In progress". Show git status first.`
- **Checks red after 3 tries:** `Stop. Explain the root cause and two options.`
- **Out of scope work appeared:** `Put it in TODO Follow-ups and continue.`
- **Wrong account's changes uncommitted:** `Show git status and the last handoff entry; ask me before touching them.`
- **Usage limit reached on one account:** let it finish the current step if it can, then `/handoff`; switch to the other alias and `/catchup`.

## Part F — Rules you enforce

- Master only, push after every sub-phase, no force-push, no branch.
- No secrets in chat or commits; you type secrets into `.env` yourself.
- Ask before anything destructive (`docker compose down -v`, dropping databases).
- `COUNTERSIGN_SAME_OFFICER_ALLOWED` stays a development-only setting; never on for a server.
- No masking; realistic invented data; every value from settings.
