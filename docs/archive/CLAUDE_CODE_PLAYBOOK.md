# Claude Code playbook — building the DSCC E-Rickshaw system phase by phase

This is the manual for **you** (the human driving Claude Code). It is not pasted into Claude Code. Claude Code reads the repository files by itself; you send short messages that point it at one sub-phase at a time.

**Git workflow: one branch, `master`.** No feature branches, no merges. Claude Code commits on `master` at the end of every sub-phase (only after its checks pass) and tags `phase-<n>` at the end of each phase. These rules are in `AGENTS.md` §8, so Claude Code follows them automatically.

---

## Part A — One-time setup (you, in a terminal)

1. **Install:** Git, Docker Desktop (or Docker Engine + Compose v2), Node 22 LTS, Python 3.12, `pre-commit`, GitHub CLI `gh` (optional), and Claude Code.
2. **Create the repository:**
   ```bash
   unzip dscc-erickshaw-docs.zip
   cd dscc-erickshaw
   git init -b master
   git add .
   git commit -m "docs: initial documentation pack"
   # optional backup on GitHub:
   gh repo create dscc-erickshaw --private --source . --push
   ```
3. **Gmail for email codes:** a dedicated project account → 2-Step Verification on → App passwords → create one. You will type it into `.env` yourself after P0.1. Never paste it into Claude Code.
4. **Phone:** an authenticator app (Google Authenticator/Aegis) for staff TOTP.
5. **Start Claude Code in the repo:**
   ```bash
   claude
   ```
6. **Controls:** `Shift+Tab` toggles plan mode · `/clear` fresh session · `/model` switch model · `Esc` interrupt. Allow `docker compose`, `make`, `git add/commit/tag/push`, `npm`, `pip`, `pytest`. **Deny** deleting volumes, dropping databases, `git reset --hard`, `git push --force`.

### Start of any new session (when you don't remember where you were)
```
Read STATUS.md and TODO.md. Tell me: the last completed sub-phase, anything in
progress, and the next sub-phase with its prompt file. Do not change anything.
```

### First message (once per project)
```
Read STATUS.md, TODO.md, CLAUDE.md, AGENTS.md, docs/WORKPLAN.md and
docs/prompts/CLAUDE_CODE_PLAYBOOK.md. Do not build anything.
Check which tools are installed (git, docker, docker compose, node, python3,
pre-commit) and their versions, and tell me what is missing.
Confirm the git rules you will follow (AGENTS.md §8) in 3 lines.
```

---

## Autopilot (recommended) — one command per sub-phase

The repo contains Claude Code commands in `.claude/commands/`:

| Command | What it does |
| --- | --- |
| `/subphase P0.2` (also `0.2`, `02`, `next`) | Reads STATUS/TODO/prompt → pre-flight checks → plan (shown, not waiting) → build → Verify → review (independent `phase-reviewer` subagent for ★) → fixes → TODO.md + STATUS.md → commit on master → report with Completed / Next |
| `/phase-done 0` | Phase exit check → STATUS.md → commit → tag `phase-0` |
| `/where` | Read-only: where we are and the exact next command |
| `/audit-phase 0` | After a phase is closed: audits every sub-phase prompt of that phase against the code (read-only `subphase-auditor` per sub-phase), builds missing items, fixes bugs with regression tests, runs the full suite, writes `docs/reports/audit-phase-0.md`, commits, tags `phase-0-audited` |

It stops only for: a decision the docs don't settle, a secret or real account, anything destructive, a failed pre-flight check, checks still red after 3 attempts, or a new dependency. `.claude/settings.json` pre-approves safe commands (make, docker compose, git add/commit, npm, pytest…) and blocks branches, force-push, `reset --hard` and volume deletion.

Routine: `/clear` → (`/model` if the playbook suggests Opus) → `/subphase next` → answer any question → do the "Needs you" checks → at the end of a phase `/phase-done <n>` → `/clear` → `/audit-phase <n>`. If your own check finds a problem: `Fix: <what you saw>. Re-run Verify, update STATUS.md, commit on master with Refs: <ID>.`

The 5 manual messages below are the fallback when you want to approve each step yourself.

---

## Part B — The 5 messages for every sub-phase

Replace `P0.1` with the sub-phase ID from Part C. Nothing else changes.

**Message 1 — plan** (press `Shift+Tab` until plan mode shows first)
```
We are starting sub-phase P0.1 on master.
Find its section in docs/prompts/CLAUDE_CODE_PLAYBOOK.md Part C.
1. Read STATUS.md, TODO.md, CLAUDE.md, AGENTS.md and the prompt file in full,
   plus every file in its "Read first" section.
2. Check git status is clean and the dependencies are committed on master (git log).
3. Apply the "Extra instruction" from the playbook.
4. Give me your plan: files to create or change in order, migrations, tests,
   and anything unclear or conflicting with the docs.
Do not write any files until I approve.
```
Read the plan. If something is out of scope: `Remove X, it belongs to P3.2. Show the plan again.`

**Message 2 — build** (press `Shift+Tab` to leave plan mode)
```
Plan approved. Implement it step by step on master. Do not commit yet.
Run the relevant tests after each step. If a decision is not covered by the
docs, stop and ask me.
```

**Message 3 — verify**
```
Run every command in the "Verify" section of the P0.1 prompt file and paste the
real outputs. Fix anything red and run again. Then list the "Done when" items
and the "You check" items from the playbook that need me.
```
Now do the **You check** items from Part C yourself.

**Message 4 — docs + commit**
```
Update the docs listed in the prompt's docs section (CHANGELOG.md and any others whose
facts changed), then update TODO.md and STATUS.md as in AGENTS.md §10b. Run `make ci`
(once it exists). If everything is green, commit on master with a conventional message
and footer "Refs: P0.1".
Push if a remote exists. Show me `git log --oneline -5`.
```

**Message 5 — report**
```
Give me the final report in the CLAUDE.md format, starting with the
Completed / Next sub-phase / Next to-do / Needs you block.
```

Then `/clear` and start the next sub-phase.

### End of each phase (after its last sub-phase)
```
Phase <n> is complete. Run the phase exit check in docs/prompts/HOW_TO_USE.md
for Phase <n>, paste the outputs, mark the phase done in STATUS.md, commit, then create
the tag: git tag -a phase-<n> -m "Phase <n> complete". Push master and tags if a
remote exists.
```
The tag is your restore point: `git diff phase-2..HEAD` shows everything since Phase 2.

### Review (required for ★ sub-phases; 10 minutes, saves days)
After Message 5, type `/clear`, then:
```
Review the last commit(s) for <ID> on master (git log, git show). Do not change code.
Read AGENTS.md §4–5, docs/TESTING.md §6, the prompt file for <ID>, and the extra review
points for this phase in docs/prompts/HOW_TO_USE.md. Report ranked by severity with
file:line: scope violations, hard-rule violations (regulated values in code, missing
zone scope, missing audit, missing transaction/lock, PII leaks), missing tests,
missing Bangla/English strings, risks for later phases.
```
If it finds problems:
```
Fix review findings 1–N for <ID>. Stay inside scope. Run the Verify section again,
paste outputs, then commit on master as "fix(<area>): review findings" with "Refs: <ID>".
```

### Recovery messages
**Session long or confused**
```
Stop. Fill the "In progress" section of STATUS.md and mark <ID> [~] in TODO.md
(AGENTS.md §10b). Commit only if tests are green; otherwise tell me.
```
then `/clear` and:
```
Continue sub-phase <ID>. Read STATUS.md, TODO.md, CLAUDE.md, AGENTS.md, the prompt
file, git status and git diff. Tell me what is done and what remains, then continue
with that only.
```
**Same error three times**
```
Stop changing code. Explain the root cause of the error below and two possible
fixes with trade-offs. Wait for my choice.
<paste error>
```
**It wants to weaken a test or check**
```
No. AGENTS.md hard rule 14: fix the code, not the test. Show me why the test fails.
```
**A sub-phase went badly and you want to throw away uncommitted work**
```
Show me git status and git diff --stat. Then discard all uncommitted changes
(git restore . and git clean -fd for new files) after I confirm.
```
**Decision not in the docs**
```
Decision: <your answer>. Record it in docs/DECISIONS.md as a new ADR and continue.
```

---

## Part C — Sub-phases

"Needs done" = committed on `master` with Verify green.

**Execution order (Revision W, 25 Nov 2026):** W0.1 → W0.2 → W1.1 → W1.2 → W1.3 → W2.1 → W2.2 → W3.1 → W3.2 → W4.1 → W4.2 → W5.1 → W5.2 → W5.3 → W6.1 → W6.2 → W6.3 → W7.1 → W7.2 → W8.1 → W8.2 → W9.1 → W9.2 → W10.1 → W10.2 → W11.1 → W12.1 → W12.2 → Phase 7. Superseded: R6.1, R7.1, P4.3, P5.4, P5.5, P6.x, P8.x, P9.x.

_Previous order (Revision R, historical):_ P5.3 → R0.1 → R1.1 → R1.2 → R1.3 → R2.1 → R2.2 → R2.3 → R3.1 → R3.2 → R3.3 → R4.1 → R4.2 → P4.2 → R7.1 → P4.3 → R5.1 → R5.2 → R5.3 → R6.1 → P5.4 → P6.1 → P5.5 → P6.2 → P6.3 → P7.1 → P7.2 → P7.3 → P7.4 → P8.1 → P8.2 → P8.3 → P9.3 → (P9.1 → P9.2 if GPS) → F1 → F2 (future). The sections below are grouped by phase, not by this order. Prompts P4.2, P4.3, P5.4, P5.5, P6.1, P6.2, P7.1, P8.1 have an "Amendments from Revision R" section 0.


### Phase 0 — Foundation

Goal: running stack, login (staff TOTP, citizen email code), bilingual themed shells, CI. **Exit:** `HOW_TO_USE.md` §6.6, then tag `phase-0`.

#### 1. P0.1 — Repository & Docker stack

| | |
| --- | --- |
| Prompt file | `docs/prompts/P0.1-repo-docker.md` |
| Model | Sonnet |
| Needs done | nothing (docs committed on master) |
| Extra instruction | Infrastructure only: no Django or React code. Pin every image tag and verify each tag exists. |
| Say no to | Using `latest` tags; trying to create Django/React files; removing a health check to make it 'pass'. |
| You check | Keycloak console opens at :8081; test mail visible in Mailpit (:8025); then set `EMAIL_MODE=gmail` + app password in `.env` and run `make mail-test TO=<you>` once. |

```bash
# commands you can run yourself after Message 3
cp .env.example .env
make config
make up && make ps
make smoke
make mail-test
```

In Messages 1–5 use `P0.1`. Commit footer `Refs: P0.1`.

#### 2. P0.2 — Backend skeleton

| | |
| --- | --- |
| Prompt file | `docs/prompts/P0.2-backend-skeleton.md` |
| Model | Sonnet |
| Needs done | P0.1 |
| Extra instruction | Create `AUTH_USER_MODEL='iam.User'` before the first migration. No domain models besides the minimal user. |
| Say no to | Running `migrate` before the custom user exists; auto-migrating in the entrypoint. |
| You check | `/api/docs/` loads; `make createsuperuser` then log in at `/admin/`. |

```bash
# commands you can run yourself after Message 3
COMPOSE_PROFILES=backend make up
make migrate
make test-be && make lint
curl -s localhost:8080/api/v1/health/ | jq
```

In Messages 1–5 use `P0.2`. Commit footer `Refs: P0.2`.

#### 3. P0.3 — Frontend shell

| | |
| --- | --- |
| Prompt file | `docs/prompts/P0.3-frontend-shell.md` |
| Model | Sonnet |
| Needs done | P0.1, P0.2 |
| Extra instruction | Match `docs/design/dscc-dashboard.html` for layout and tokens. Every string through i18n, both languages. |
| Say no to | Hard-coded colours or text; Google Fonts loaded at runtime; deep links 404ing in Vite. |
| You check | Open `/officer/` at desktop and phone width; switch বাং/EN and the three themes; reload keeps both. |

```bash
# commands you can run yourself after Message 3
make up
make test-fe && make lint
docker compose exec frontend npm run build
make e2e
```

In Messages 1–5 use `P0.3`. Commit footer `Refs: P0.3`.

#### 4. P0.4 — Keycloak & authentication ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P0.4-keycloak-auth.md` |
| Model | Opus if available |
| Needs done | P0.2 and P0.3 |
| Extra instruction | Citizen login = email + one-time code via the community email-OTP provider; pin Keycloak to the provider's target version. If passwordless citizen login cannot work with it, STOP and report before writing any custom SPI. |
| Say no to | Secrets in the realm JSON; Direct Access Grants enabled; skipping TOTP for real staff. |
| You check | Log in as `officer@dscc.local` and enrol TOTP with your phone; register a citizen and use the emailed code (Mailpit, then Gmail); try 5 wrong passwords; log out. |

```bash
# commands you can run yourself after Message 3
make nuke && make up && make migrate && make seed-dev-users
make kc-config
make test && make e2e && make smoke
```

In Messages 1–5 use `P0.4`. Commit footer `Refs: P0.4`.

#### 5. P0.5 — CI & quality gates

| | |
| --- | --- |
| Prompt file | `docs/prompts/P0.5-ci-quality-gates.md` |
| Model | Sonnet |
| Needs done | P0.2–P0.4 |
| Extra instruction | Local `make ci` must run the same checks as GitHub Actions. Never lower a coverage gate. |
| Say no to | Workflows that call different commands than the Makefile; unpinned third-party actions. |
| You check | Push `master` to GitHub and see all checks green; block force pushes on `master` (README instructions). |

```bash
# commands you can run yourself after Message 3
make ci
docker run --rm -v "$PWD":/repo -w /repo rhysd/actionlint:latest
```

In Messages 1–5 use `P0.5`. Commit footer `Refs: P0.5`.


### Phase 1 — Core framework & masters

Goal: rules, calendar, numbering, files, audit, RBAC with custom roles and zone scope, geography, fees admin. **Exit:** §7.5, tag `phase-1`.

#### 6. P1.1 — Core framework

| | |
| --- | --- |
| Prompt file | `docs/prompts/P1.1-core-framework.md` |
| Model | Sonnet |
| Needs done | Phase 0 |
| Extra instruction | Regulated values only through `core_regulatory_rule`; seed REG_VALIDITY_YEARS as two versions (5 then 12 from 2026-11-01). Do not invent holiday dates. |
| Say no to | Magic numbers in code; audit rows containing PII; non-reversible migrations. |
| You check | Check the loaded 2026 holidays against the official government list and add missing ones; upload a PDF on `/officer/dev/upload` and find it in the Audit log. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make seed
make test && make lint && make ci
```

In Messages 1–5 use `P1.1`. Commit footer `Refs: P1.1`.

#### 7. P1.2 — Identity & access ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P1.2-identity-access.md` |
| Model | Opus if available |
| Needs done | P1.1 |
| Extra instruction | Every viewset declares a permission map; missing mapping = deny. Out-of-scope records return 404. |
| Say no to | Permission checks only in the UI; caching access without invalidation; admin able to lock themselves out. |
| You check | Create a custom role + user in the UI, log in as that user in a private window, confirm menu/403/disable work. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make seed-dev-users
make test && make e2e && make ci
```

In Messages 1–5 use `P1.2`. Commit footer `Refs: P1.2`.

#### 8. P1.3 — Geo masters

| | |
| --- | --- |
| Prompt file | `docs/prompts/P1.3-geo-masters.md` |
| Model | Sonnet |
| Needs done | P1.2 |
| Extra instruction | All geography is SAMPLE until DSCC provides official data; zone boundary = union of its wards. |
| Say no to | Invented ward names presented as official; colours failing the white-text contrast check. |
| You check | Change a zone colour (contrast check), move 3 wards between zones, see the map update. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed
make test && make ci
curl -s localhost:8080/api/v1/public/zones/ | jq
```

In Messages 1–5 use `P1.3`. Commit footer `Refs: P1.3`.

#### 9. P1.4 — Rules, fees & calendar admin

| | |
| --- | --- |
| Prompt file | `docs/prompts/P1.4-rules-fees-calendar.md` |
| Model | Sonnet |
| Needs done | P1.1, P1.2 |
| Extra instruction | Never edit an effective row in place: change = new version from a date. Fees from Schedule II; four DSCC-pending fees inactive. |
| Say no to | Float money; back-dating without super_admin + reason. |
| You check | Change REG_2P from next month and confirm today's quote is unchanged; flip NID limit WARN↔BLOCK; mark a holiday. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed
make test && make ci
```

In Messages 1–5 use `P1.4`. Commit footer `Refs: P1.4`.


### Phase 2 — Registry

Goal: persons (protected NID), vehicles, garages, driver shifts, counter wizard, profiles. **Exit:** §8.5, tag `phase-2`.

#### 10. P2.1 — Person registry ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P2.1-person-registry.md` |
| Model | Opus if available |
| Needs done | Phase 1 |
| Extra instruction | NID: encrypt + HMAC hash + last 4 only; never log it; reveal requires permission + reason + audit. Test data NIDs start with 999. |
| Say no to | Plain NIDs in logs, fixtures, URLs or error messages; changing the pepper. |
| You check | Create a person with a Bangla-digit NID; create again (409); reveal with reason; check the Audit log. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make ci
make psql  # select nid_last4, length(nid_encrypted) from person_person limit 3;
```

In Messages 1–5 use `P2.1`. Commit footer `Refs: P2.1`.

#### 11. P2.2 — Vehicles, ownership, garages & assignments

| | |
| --- | --- |
| Prompt file | `docs/prompts/P2.2-vehicles-garages.md` |
| Model | Sonnet |
| Needs done | P2.1 |
| Extra instruction | Use DB exclusion constraints for ownership, driver shifts and primary garage, with tests that hit the database. |
| Say no to | Overlap checks only in Python; chassis/motor not normalised before the unique check. |
| You check | Assign DAY + NIGHT drivers, try a second DAY (refused); place a garage on the map and check the ward. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make ci
```

In Messages 1–5 use `P2.2`. Commit footer `Refs: P2.2`.

#### 12. P2.3 — Assisted entry wizard

| | |
| --- | --- |
| Prompt file | `docs/prompts/P2.3-assisted-entry-wizard.md` |
| Model | Sonnet (Opus for submit transaction) |
| Needs done | P2.2 |
| Extra instruction | Persons/vehicles are created only on submit, in one transaction. Reuse P2.1/P2.2 services; no duplicated logic. |
| Say no to | Half-created records from abandoned drafts; SLA computed in calendar days instead of working days. |
| You check | Walk the whole wizard as `operator@dscc.local`; leave half-way and resume; check the SLA date. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed-dev-users
make test && make e2e && make ci
```

In Messages 1–5 use `P2.3`. Commit footer `Refs: P2.3`.

#### 13. P2.4 — Profiles & timeline

| | |
| --- | --- |
| Prompt file | `docs/prompts/P2.4-profiles-360.md` |
| Model | Sonnet |
| Needs done | P2.2 (P2.3 recommended) |
| Extra instruction | Freeze the profile payload field names (contract for later phases); not-yet-available sections return null. |
| Say no to | Profiles leaking out-of-scope vehicles; broken Bangla in the driver card PDF. |
| You check | Open the 3 profiles for the wizard's application; print one; check the driver card PDF Bangla carefully. |

```bash
# commands you can run yourself after Message 3
make test && make ci
```

In Messages 1–5 use `P2.4`. Commit footer `Refs: P2.4`.


### Phase 3 — Applications & approval

Goal: citizen applications, approval engine, fitness, plate/QR/Blue Book, limits and appeals, notifications. Go slower here. **Exit:** §9.5, tag `phase-3`.

#### 14. P3.1 — Citizen apply & track

| | |
| --- | --- |
| Prompt file | `docs/prompts/P3.1-citizen-apply-track.md` |
| Model | Sonnet |
| Needs done | Phase 2 |
| Extra instruction | Reuse the P2.3 submit services (channel ONLINE). Citizen NID linking refusals must use one neutral message. |
| Say no to | Citizen endpoints without object-level checks; revealing whether an NID exists. |
| You check | Do the whole citizen journey on your phone (use the LAN IP); try linking someone else's NID. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make e2e && make ci
```

In Messages 1–5 use `P3.1`. Commit footer `Refs: P3.1`.

#### 15. P3.2 — Approval engine ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P3.2-approval-engine.md` |
| Model | Opus if available |
| Needs done | P3.1 |
| Extra instruction | Snapshot policy steps per application. All task actions under `select_for_update` on the application. Events via `core.events` on commit. |
| Say no to | Two approvers both completing the same task; editing a policy changing running applications. |
| You check | Run one application through Reviewer → Inspector → Traffic → Approver; return/resubmit; clarification; escalate. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make e2e && make ci
```

In Messages 1–5 use `P3.2`. Commit footer `Refs: P3.2`.

#### 16. P3.3 — Fitness & inspection

| | |
| --- | --- |
| Prompt file | `docs/prompts/P3.3-fitness-inspection.md` |
| Model | Sonnet |
| Needs done | P3.2 |
| Extra instruction | Limits (horn 40 dB, speed 25 km/h) read from rules at inspection time and stored on the result. |
| Say no to | Inspector able to override a measured failure; certificate valid before countersign. |
| You check | Pass and fail inspections; countersign from the Traffic task; open both PDFs. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make ci
```

In Messages 1–5 use `P3.3`. Commit footer `Refs: P3.3`.

#### 17. P3.4 — Registration issuance ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P3.4-registration-issuance.md` |
| Model | Opus if available |
| Needs done | P3.3 |
| Extra instruction | Issue registration atomically under locks; generate PDFs after commit; QR = token + Ed25519 signature. |
| Say no to | Duplicate plate serials under concurrency; PDF errors rolling back registrations. |
| You check | View the plate PDF, scan its QR with your phone, tamper the `s=` value and see invalid signature; read the Blue Book. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make ci
```

In Messages 1–5 use `P3.4`. Commit footer `Refs: P3.4`.

#### 18. P3.5 — Limits, rejection, appeals, other types ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P3.5-limits-rejection-appeals.md` |
| Model | Opus if available |
| Needs done | P3.4 |
| Extra instruction | NID limit and zone quota re-checked under row locks at issuance, with thread-based tests. |
| Say no to | Counting rules duplicated in several places; appeals decided by same-rank users. |
| You check | 6th vehicle with WARN then BLOCK; reject → letter → appeal → overturn; transfer; cancel. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make e2e && make ci
```

In Messages 1–5 use `P3.5`. Commit footer `Refs: P3.5`.

#### 19. P3.6 — Notifications

| | |
| --- | --- |
| Prompt file | `docs/prompts/P3.6-notifications.md` |
| Model | Sonnet |
| Needs done | P3.2 (P3.5 recommended) |
| Extra instruction | Recipients' language; no NID in any message; Gmail rate guard; retries with dedup key. |
| Say no to | Emails sent synchronously in requests; templates missing one language. |
| You check | Watch Mailpit during a full application run; once with `EMAIL_MODE=gmail` to your inbox; check Bangla text. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make e2e && make ci
```

In Messages 1–5 use `P3.6`. Commit footer `Refs: P3.6`.


### Phase 4 — Revenue

Goal: invoices and yearly renewals, payments (mock first), reconciliation, refunds. **Exit:** §10.5, tag `phase-4`. Ask DSCC for merchant accounts now.

#### 20. P4.1 — Invoices, dues & annual cycles

| | |
| --- | --- |
| Prompt file | `docs/prompts/P4.1-invoices-annual-cycles.md` |
| Model | Sonnet (Opus for cycles) |
| Needs done | Phase 3 |
| Extra instruction | Registration fee is invoiced with the application (Rule 4(2)(c)). Add `make simulate-days` for time travel. |
| Say no to | Fee amounts recomputed on old invoices; cycles beyond economic life. |
| You check | Read one invoice PDF (Bangla amount in words); watch a vehicle go OVERDUE then eligible again after paying. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make ci
make simulate-days DAYS=320
```

In Messages 1–5 use `P4.1`. Commit footer `Refs: P4.1`.

#### 21. P4.2 — Payment channels ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P4.2-payment-channels.md` |
| Model | Opus if available |
| Needs done | P4.1 |
| Extra instruction | Real gateway adapters only from official provider docs; anything unverified marked TODO(PAYMENT-DOCS) and disabled. Mark paid only after query() confirms. |
| Say no to | Guessed endpoints/fields; float money; double application on duplicate callbacks. |
| You check | Pay through every mock channel with Success/Fail/Cancel/Delay; counter cash; bank slip; reverse one payment. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make e2e && make ci
```

In Messages 1–5 use `P4.2`. Commit footer `Refs: P4.2`.

#### 22. P4.3 — Finance operations

| | |
| --- | --- |
| Prompt file | `docs/prompts/P4.3-finance-operations.md` |
| Model | Sonnet |
| Needs done | P4.2 |
| Extra instruction | Maker/checker for missing payments and refunds; revenue = SUCCESS minus REVERSED; fiscal year Jul–Jun. |
| Say no to | Same user able to decide and record a refund. |
| You check | Reconcile a mock statement; resolve 2 mismatches; refund with two different users; close a counter day. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make ci
make mock-statement CHANNEL=bkash DATE=$(date +%F)
```

In Messages 1–5 use `P4.3`. Commit footer `Refs: P4.3`.


### Phase 5 — Insight (demo milestone)

Goal: KPI layer, dashboard, map, reports, demo data. **Order:** P5.1 → P5.2 → P5.3 → P5.4 → **P6.1** → P5.5. **Exit (M1 demo):** §11.5, tag `phase-5`.

#### 23. P5.1 — Status view & KPI layer ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P5.1-status-kpi-layer.md` |
| Model | Opus if available |
| Needs done | Phase 4 |
| Extra instruction | SQL view must give the same eligibility as `fleet/eligibility.py` (parity test). 'Operating now' always labelled observed. |
| Say no to | Pages computing their own KPIs; un-scoped queries in selectors. |
| You check | Read `/reports/questions/` for today and for Zone গ this month; check numbers make sense. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make ci
make refresh-kpis
```

In Messages 1–5 use `P5.1`. Commit footer `Refs: P5.1`.

#### 24. P5.2 — Admin & zone dashboards

| | |
| --- | --- |
| Prompt file | `docs/prompts/P5.2-admin-dashboard.md` |
| Model | Sonnet |
| Needs done | P5.1 |
| Extra instruction | Match the mockup; every tile drills down; filters in the URL; numbers only from P5.1 endpoints. |
| Say no to | Charts ignoring theme/language; tiles visible without permission. |
| You check | Compare with the mockup in 3 themes × 2 languages; click every tile. |

```bash
# commands you can run yourself after Message 3
make test && make e2e && make ci
```

In Messages 1–5 use `P5.2`. Commit footer `Refs: P5.2`.

#### 25. P5.3 — Map view

| | |
| --- | --- |
| Prompt file | `docs/prompts/P5.3-map-view.md` |
| Model | Sonnet |
| Needs done | P5.1 |
| Extra instruction | Tiles only from `VITE_MAP_TILE_URL`; GeoJSON simplified by zoom and cached; scope on counts and garages. |
| Say no to | Raw scan points sent to the browser; hard-coded tile host. |
| You check | Toggle every layer; click a zone and a garage; search a plate; try on your phone. |

```bash
# commands you can run yourself after Message 3
make test && make e2e && make ci
```

In Messages 1–5 use `P5.3`. Commit footer `Refs: P5.3`.

#### 26. P5.4 — Reports

| | |
| --- | --- |
| Prompt file | `docs/prompts/P5.4-reports.md` |
| Model | Sonnet |
| Needs done | P5.1 |
| Extra instruction | Async exports with expiry; emails carry links, never attachments; Bangla in PDF, Excel and CSV. |
| Say no to | Exports bypassing scope; huge exports in the request thread. |
| You check | Export one report in PDF, Excel, CSV and open each. |

```bash
# commands you can run yourself after Message 3
make test && make ci
```

In Messages 1–5 use `P5.4`. Commit footer `Refs: P5.4`.

#### 27. P6.1 — QR scan & verify (run before P5.5)

| | |
| --- | --- |
| Prompt file | `docs/prompts/P6.1-scan-verify.md` |
| Model | Sonnet (Opus for offline sync) |
| Needs done | P3.4, P5.1 |
| Extra instruction | Apply section 0 (Revision R): public verify retired; field PWA for logged-in staff reads /q/{token} links. Add `make dev-https` for phone testing. |
| Say no to | Trusting client-side scan results; camera tested only on localhost. |
| You check | Scan a plate with your phone camera (login → vehicle profile) and with the field app; airplane-mode test for sightings. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make e2e && make ci
make dev-https
```

In Messages 1–5 use `P6.1`. Commit footer `Refs: P6.1`.

#### 28. P5.5 — Demo data & demo script

| | |
| --- | --- |
| Prompt file | `docs/prompts/P5.5-demo-data.md` |
| Model | Sonnet |
| Needs done | P5.2–P5.4 (+ P6.1) |
| Extra instruction | Build demo data through real services with time travel; only 999-prefix NIDs; demo exemptions only in DEMO_MODE. |
| Say no to | Raw inserts skipping audit/numbering; demo data mixed into a real database. |
| You check | Rehearse `docs/demo/DEMO_SCRIPT.md` twice on the presentation machine, timing it. |

```bash
# commands you can run yourself after Message 3
make demo-reset && make demo-check
make test && make ci
```

In Messages 1–5 use `P5.5`. Commit footer `Refs: P5.5`.


### Phase 6 — Field & enforcement

Goal: enforcement, complaints and accidents (P6.1 already done before P5.5). **Exit:** §12.5, tag `phase-6`. Ask DSCC for fine amounts.

#### 29. P6.2 — Enforcement ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P6.2-enforcement.md` |
| Model | Opus if available |
| Needs done | P6.1 |
| Extra instruction | Fine amounts are configurable (none in the Gazette). Evidence append-only with SHA-256. No automatic penalties. |
| Say no to | Deleting evidence; actions without legal_ref/audit; appeal overturn not reversing effects. |
| You check | Record a violation from the field app; confirm; fine → pay; suspend → QR shows SUSPENDED; appeal overturn. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make e2e && make ci
```

In Messages 1–5 use `P6.2`. Commit footer `Refs: P6.2`.

#### 30. P6.3 — Complaints & accidents

| | |
| --- | --- |
| Prompt file | `docs/prompts/P6.3-complaints-accidents.md` |
| Model | Sonnet |
| Needs done | P6.2 |
| Extra instruction | Public complaints need an email code; complainant contact visible only to `case.manage`. |
| Say no to | Public status page showing internal notes or officer names. |
| You check | File a complaint from a plate's verify page on your phone; check the status page; record an accident. |

```bash
# commands you can run yourself after Message 3
make migrate && make seed && make test && make e2e && make ci
```

In Messages 1–5 use `P6.3`. Commit footer `Refs: P6.3`.


### Phase 7 — Production readiness

Goal: secure, fast, deployed, imported, trained. Ask DSCC for servers, hostnames, certificates, backup storage, retention periods and legacy data at the start. **Exit (M2 pilot):** §13.5, tag `phase-7`.

#### 31. P7.1 — Security hardening ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P7.1-security-hardening.md` |
| Model | Opus if available |
| Needs done | Phase 6 |
| Extra instruction | Endpoint coverage test must reach zero gaps. App DB role cannot UPDATE/DELETE append-only tables. |
| Say no to | Weakening CSP to make something work; allow-listing vulnerabilities without expiry. |
| You check | Read the ZAP and scanner reports; click through every major screen under the new CSP. |

```bash
# commands you can run yourself after Message 3
make ci && make e2e
docker compose exec backend python manage.py check --deploy --settings=config.settings.prod
docker compose exec backend python manage.py check_prod_safety
```

In Messages 1–5 use `P7.1`. Commit footer `Refs: P7.1`.

#### 32. P7.2 — Performance & scalability

| | |
| --- | --- |
| Prompt file | `docs/prompts/P7.2-performance.md` |
| Model | Sonnet (Opus for partitioning) |
| Needs done | P7.1 |
| Extra instruction | Perf work only on the separate perf database. Partition migration must be resumable. |
| Say no to | Running the perf generator against the dev DB; removing tests to speed CI. |
| You check | Read the baseline vs final table; confirm the reference VM matches what DSCC will provide. |

```bash
# commands you can run yourself after Message 3
make perf-data && make perf-up
k6 run perf/k6/officer_mix.js
make ci
```

In Messages 1–5 use `P7.2`. Commit footer `Refs: P7.2`.

#### 33. P7.3 — Deployment & operations

| | |
| --- | --- |
| Prompt file | `docs/prompts/P7.3-deployment-operations.md` |
| Model | Sonnet |
| Needs done | P7.2 |
| Extra instruction | Secrets as files; migrations expand/contract; backups encrypted and off-host; restore actually performed. |
| Say no to | Secrets in compose files or git; backups on the same host. |
| You check | Deploy to a staging VM yourself; receive a test alert email; roll back once. Keep the backup private key offline. |

```bash
# commands you can run yourself after Message 3
make ci
make deploy ENV=staging VERSION=<tag>
make restore-drill HOST=<scratch>
```

In Messages 1–5 use `P7.3`. Commit footer `Refs: P7.3`.

#### 34. P7.4 — UAT, data migration, training & go-live

| | |
| --- | --- |
| Prompt file | `docs/prompts/P7.4-uat-migration-training.md` |
| Model | Sonnet |
| Needs done | P7.3 |
| Extra instruction | Imports use the app's validators/services; every imported record has provenance; rollback by batch. |
| Say no to | Import code bypassing business rules; plate serial conflicts ignored. |
| You check | Import the sample file, read the error report, roll back, re-import; read one Bangla manual end to end. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make ci
make import-dry-run TYPE=registrations FILE=docs/uat/import-templates/samples/registrations_sample.xlsx
```

In Messages 1–5 use `P7.4`. Commit footer `Refs: P7.4`.


### Phase 8 — AI assistant

Goal: Bangla/English assistant on a local Qwen model, measured on the 200-question set. **Exit (M3):** §14.5, tag `phase-8`.

#### 35. P8.1 — Assistant tools & query understanding

| | |
| --- | --- |
| Prompt file | `docs/prompts/P8.1-assistant-tools.md` |
| Model | Sonnet |
| Needs done | Phase 7 (at least P5.1, P6.3) |
| Extra instruction | Read-only tools only; tools must cover every expected tool/param in `docs/ai/eval/questions_v1.yaml`. Tune with the dev split only. |
| Say no to | Tools returning NID/mobile/address; new SQL inside tools instead of selectors. |
| You check | Read the router baseline per language; check sample Bangla template answers. |

```bash
# commands you can run yourself after Message 3
make test && make ci
docker compose exec backend python manage.py assistant_router_baseline --split dev
```

In Messages 1–5 use `P8.1`. Commit footer `Refs: P8.1`.

#### 36. P8.2 — Local LLM runtime & Ask panel

| | |
| --- | --- |
| Prompt file | `docs/prompts/P8.2-local-llm-ask-panel.md` |
| Model | Sonnet (Opus for orchestrator) |
| Needs done | P8.1 |
| Extra instruction | Start with a small Qwen 2.5 via Ollama (verify exact tag). Default answer mode hybrid; every number must come from tool results. |
| Say no to | Calling external AI APIs; few-shot examples taken from the test split. |
| You check | Ask 10 questions in Bangla and 10 in English; try the PII and delete refusals. |

```bash
# commands you can run yourself after Message 3
make ai-up && make ai-pull MODEL=qwen2.5:3b
make test && make ci
```

In Messages 1–5 use `P8.2`. Commit footer `Refs: P8.2`.

#### 37. P8.3 — Evaluation & model choice

| | |
| --- | --- |
| Prompt file | `docs/prompts/P8.3-evaluation-model-choice.md` |
| Model | Sonnet |
| Needs done | P8.2 |
| Extra instruction | Run all 400 prompts; test split max 3 runs; if Qwen 2.5 misses targets, try `qwen3.5:9b` (verify tag). Record decision in ADR-025. |
| Say no to | Tuning on test questions; editing questions_v1 after the first test run. |
| You check | Read the comparison table; score 40 Bangla answers in the human review sheet; agree the model decision. |

```bash
# commands you can run yourself after Message 3
make eval-db
docker compose exec backend python manage.py ai_eval --model qwen2.5:3b --mode hybrid --lang both --split dev
make ci
```

In Messages 1–5 use `P8.3`. Commit footer `Refs: P8.3`.


### Phase 9 — Integrations (GPS optional; no EC/BRTA)

Goal: NID ownership summary and DNCC sharing (no EC/BRTA); GPS only if adopted. **Order:** P9.3, then P9.1 → P9.2 only with GPS. **Exit (M4):** §15.4, tag `phase-9`.

#### 38. P9.3 — NID ownership & DNCC sharing ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/P9.3-nid-ownership-dncc-sharing.md` |
| Model | Sonnet (Opus for signing) |
| Needs done | Phase 7 |
| Extra instruction | One ownership-count service used everywhere. No EC or BRTA calls. Exchange shares only hash + count, signed; sharing off by default. |
| Say no to | Duplicate counting code left in old places; raw NIDs in export files. |
| You check | Check the Owner profile card for 4 kinds of owner; run the counter check; open an export file. |

```bash
# commands you can run yourself after Message 3
make migrate && make test && make ci
docker compose exec backend python manage.py intercc_export --dry-run
```

In Messages 1–5 use `P9.3`. Commit footer `Refs: P9.3`.

#### 39. P9.1 — GPS devices & ingestion (only if GPS adopted)

| | |
| --- | --- |
| Prompt file | `docs/prompts/P9.1-gps-devices-ingestion.md` |
| Model | Sonnet |
| Needs done | Phase 7 |
| Extra instruction | Everything behind `GPS_ENABLED` (default false). Traccar config only from its official docs. |
| Say no to | GPS features visible with the flag off; track history without permission/audit. |
| You check | Watch 'Tracked now'; switch the flag off and confirm everything disappears. |

```bash
# commands you can run yourself after Message 3
make test && make ci
GPS_ENABLED=true make up
docker compose exec backend python manage.py gps_simulate --devices 200 --minutes 10 --speed fast
```

In Messages 1–5 use `P9.1`. Commit footer `Refs: P9.1`.

#### 40. P9.2 — Geofencing, live map & replay (only if GPS adopted)

| | |
| --- | --- |
| Prompt file | `docs/prompts/P9.2-geofencing-live-map.md` |
| Model | Opus if available |
| Needs done | P9.1 |
| Extra instruction | Debounced events; GPS creates reviewable drafts only — never automatic penalties. |
| Say no to | Alert flapping on GPS noise; auto-confirmed violations. |
| You check | Run the leave-zone and school-area scenarios; turn one event into a violation draft; replay a track. |

```bash
# commands you can run yourself after Message 3
make test && make ci
docker compose exec backend python manage.py gps_simulate --scenario leave_zone --devices 5 --speed fast
```

In Messages 1–5 use `P9.2`. Commit footer `Refs: P9.2`.


### Phase R — Revision R — DSCC change request (Nov 2026)

New features requested by DSCC. Source of truth: `docs/REVISION_R.md`. Close each R phase with `/phase-done R1` etc. and audit with `/audit-phase R1`.

**Execution order from now:** P5.3 → R0.1 → R1.1 → R1.2 → R1.3 → R2.1 → R2.2 → R2.3 → R3.1 → R3.2 → R3.3 → R4.1 → R4.2 → P4.2 → R7.1 → P4.3 → R5.1 → R5.2 → R5.3 → R6.1 → P5.4 → P6.1 → P5.5 → P6.2 → P6.3 → Phase 7 → Phase 8 → Phase 9 → F1/F2 (future).

#### 41. R0.1 — Adopt the revision plan, align the docs, remove demo data

| | |
| --- | --- |
| Prompt file | `docs/prompts/R0.1-adopt-revision-reset-data.md` |
| Model | Sonnet |
| Needs done | P5.3 committed |
| Extra instruction | Purge demo data only with the new command; do not touch code beyond the purge command. |
| Say no to | Editing models; skipping ABOUT.md. |
| You check | Read ABOUT.md and ADRs; dashboards empty without errors. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R0.1`. Commit footer `Refs: R0.1`.

#### 42. R1.1 — Colour zones, administrative zones, 75 wards and boundaries ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R1.1-zones-wards-boundaries.md` |
| Model | Opus if available |
| Needs done | R0.1 |
| Extra instruction | If geodash cannot be downloaded from the shell, stop and ask me to download it. |
| Say no to | Inventing boundaries; dropping wards that fail import. |
| You check | Open docs/geo/derived/preview.html and compare with the PDF map; confirm wards 7, 63, 73. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R1.1`. Commit footer `Refs: R1.1`.

#### 43. R1.2 — Areas (মহল্লা/এলাকা) inside wards: master, per-ward text entry, import from the map

| | |
| --- | --- |
| Prompt file | `docs/prompts/R1.2-areas-master.md` |
| Model | Sonnet |
| Needs done | R1.1 |
| Extra instruction | Produce docs/geo/derived/areas_draft.xlsx but never import it automatically. |
| Say no to | Auto-importing extracted labels. |
| You check | Correct and import the draft Excel; use the per-ward text box. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R1.2`. Commit footer `Refs: R1.2`.

#### 44. R1.3 — Structured addresses with area dropdown, ward auto-fill, and map update

| | |
| --- | --- |
| Prompt file | `docs/prompts/R1.3-addresses-and-map.md` |
| Model | Sonnet |
| Needs done | R1.2 |
| Extra instruction | Owner present address area is the registration area (snapshot on application). |
| Say no to | Leaving free-text address forms anywhere. |
| You check | Citizen form on phone: area → ward auto-fill; map admin-zone toggle. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R1.3`. Commit footer `Refs: R1.3`.

#### 45. R2.1 — Staff profiles, signatory setting, inspector/countersigner names

| | |
| --- | --- |
| Prompt file | `docs/prompts/R2.1-staff-profile-signatory.md` |
| Model | Sonnet |
| Needs done | R1.3 |
| Extra instruction | Self-service edits limited to basic fields. |
| Say no to | Letting staff edit their own designation or signature. |
| You check | Edit own profile; set card signatory; fitness PDF names. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R2.1`. Commit footer `Refs: R2.1`.

#### 46. R2.2 — Police role, 30-day sessions, login-only QR links ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R2.2-police-role-login-qr.md` |
| Model | Opus if available |
| Needs done | R2.1 |
| Extra instruction | QR URLs carry only an opaque token; verify Keycloak remember-me settings in official docs. |
| Say no to | Any public data on QR; logging NID. |
| You check | Phone camera scan → login → profile; police cannot edit; citizen sees only own portal. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R2.2`. Commit footer `Refs: R2.2`.

#### 47. R2.3 — Document and photo viewer; photos on owner and vehicle profiles

| | |
| --- | --- |
| Prompt file | `docs/prompts/R2.3-documents-photos-viewer.md` |
| Model | Sonnet |
| Needs done | R2.2 |
| Extra instruction | Inline viewing via short-lived signed URLs. |
| Say no to | Public file URLs. |
| You check | Approve using inline documents; police opens photos in another zone. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R2.3`. Commit footer `Refs: R2.3`.

#### 48. R3.1 — Manufacturer and chassis master with Excel import

| | |
| --- | --- |
| Prompt file | `docs/prompts/R3.1-manufacturer-chassis-master.md` |
| Model | Sonnet |
| Needs done | R2.3 |
| Extra instruction | Chassis numbers normalised before uniqueness. |
| Say no to | Allowing edits of USED chassis. |
| You check | Import two manufacturers' Excel; block one; replace a battery. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R3.1`. Commit footer `Refs: R3.1`.

#### 49. R3.2 — Select chassis in applications; manual entry flag for approvers ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R3.2-chassis-selection-in-applications.md` |
| Model | Opus if available |
| Needs done | R3.1 |
| Extra instruction | Reserve with a row lock on submit; USED inside the issuance transaction. |
| Say no to | Race conditions; silent edits of master data. |
| You check | Citizen selects chassis; manual entry approved and added to master. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R3.2`. Commit footer `Refs: R3.2`.

#### 50. R3.3 — Mock NID portal and "Verify NID" check

| | |
| --- | --- |
| Prompt file | `docs/prompts/R3.3-mock-nid-portal.md` |
| Model | Sonnet |
| Needs done | R3.2 |
| Extra instruction | Synthetic NIDs only (999…); mock service has its own DB and admin login. |
| Say no to | Real personal data; blocking applications on NOT_FOUND. |
| You check | Add a record in the mock portal; verify exact/partial/unknown. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R3.3`. Commit footer `Refs: R3.3`.

#### 51. R4.1 — VAT and Tax engine on every fee ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R4.1-vat-tax-engine.md` |
| Model | Opus if available |
| Needs done | R3.3 |
| Extra instruction | Tax default 0%; rates snapshotted on every invoice line. |
| Say no to | Float money; recalculating issued invoices. |
| You check | Change VAT from tomorrow; set Tax 15% then 0%. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R4.1`. Commit footer `Refs: R4.1`.

#### 52. R4.2 — Mushak-6.3 tax invoice PDF and VAT reports ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R4.2-mushak-6-3-vat-reports.md` |
| Model | Sonnet |
| Needs done | R4.1 |
| Extra instruction | Mushak serial allocated in the paid transaction; never deleted. |
| Say no to | Gaps in the serial; BIN hard-coded. |
| You check | Read a Mushak-6.3 PDF; set a dummy BIN. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R4.2`. Commit footer `Refs: R4.2`.

#### 53. R5.1 — Configurable registration/plate number and Bangla calendar dates

| | |
| --- | --- |
| Prompt file | `docs/prompts/R5.1-number-format-bangla-calendar.md` |
| Model | Opus if available |
| Needs done | P4.3 |
| Extra instruction | Global 5-digit serial; run the Bangla calendar test vectors. |
| Say no to | Per-ward serials; calendar off by one. |
| You check | Preview formats; issue two registrations. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R5.1`. Commit footer `Refs: R5.1`.

#### 54. R5.2 — DSCC licence plate PDF (yellow layout, login-only QR)

| | |
| --- | --- |
| Prompt file | `docs/prompts/R5.2-licence-plate-pdf.md` |
| Model | Sonnet |
| Needs done | R5.1 |
| Extra instruction | Create an original e-rickshaw icon; no brand images. |
| Say no to | Printing before fees are paid. |
| You check | Print A5 plate; scan QR with phone; change colour/dates. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R5.2`. Commit footer `Refs: R5.2`.

#### 55. R5.3 — Registration card PDF (two-sided, A6 and card printer)

| | |
| --- | --- |
| Prompt file | `docs/prompts/R5.3-registration-card-pdf.md` |
| Model | Sonnet |
| Needs done | R5.2 |
| Extra instruction | Draft rules from the Gazette with rule numbers; mark DRAFT. |
| Say no to | Text overflow on CR80; missing photo printing blank. |
| You check | Print A6 double-sided; CR80 proof; edit rules. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R5.3`. Commit footer `Refs: R5.3`.

#### 56. R6.1 — Owner information change application ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R6.1-owner-information-change.md` |
| Model | Opus if available |
| Needs done | R5.3 |
| Extra instruction | No task before payment; NID never changeable. |
| Say no to | Partial updates outside a transaction. |
| You check | Citizen changes address ward + photo; officer approves; new card. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make ci
```

In Messages 1–5 use `R6.1`. Commit footer `Refs: R6.1`.

#### 57. R7.1 — Seat capacity 2/4 and the "Registration fee due" stage before final approval ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/R7.1-seat-capacity-registration-fee-stage.md` |
| Model | Opus if available |
| Needs done | P4.2 |
| Extra instruction | Registration fee invoiced after Traffic countersign; Final approval opens only after payment; seat capacity 2 or 4 only. |
| Say no to | Charging print fees at first issue/renewal; VAT on the form fee; opening step 4 before payment. |
| You check | Full citizen flow to "Registration fee due" → pay → final approval; counter payment slip; overdue after simulate-days 16. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `R7.1`. Commit footer `Refs: R7.1`.


### Phase W — Revision W — workflow redesign (Nov 2026)

Workflow redesign. Source of truth: `docs/REVISION_W.md`. Order: W0.1 → … → W12.2, then Phase 7. Close with `/phase-done W1`, audit with `/audit-phase W1`.

#### 58. W0.1 — Clean baseline, data reset, area list

| | |
| --- | --- |
| Prompt file | `docs/prompts/W0.1-clean-baseline-reset.md` |
| Model | Sonnet |
| Needs done | SYSTEM_INVENTORY.md committed |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W0.1`. Commit footer `Refs: W0.1`.

#### 59. W0.2 — Re-baseline the docs to Revision W

| | |
| --- | --- |
| Prompt file | `docs/prompts/W0.2-rebaseline-docs.md` |
| Model | Sonnet |
| Needs done | W0.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W0.2`. Commit footer `Refs: W0.2`.

#### 60. W1.1 — Organisations, organisation-scoped roles and admins ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W1.1-organisations-scoped-roles.md` |
| Model | Opus if available |
| Needs done | W0.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W1.1`. Commit footer `Refs: W1.1`.

#### 61. W1.2 — Master settings split: DSCC, Police, System

| | |
| --- | --- |
| Prompt file | `docs/prompts/W1.2-settings-split.md` |
| Model | Sonnet |
| Needs done | W1.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W1.2`. Commit footer `Refs: W1.2`.

#### 62. W1.3 — Police branding, header user box, two portal ports

| | |
| --- | --- |
| Prompt file | `docs/prompts/W1.3-branding-header-two-ports.md` |
| Model | Sonnet |
| Needs done | W1.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W1.3`. Commit footer `Refs: W1.3`.

#### 63. W2.1 — Citizen accounts: email or mobile, OTP, password, one per NID ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W2.1-citizen-accounts.md` |
| Model | Opus if available |
| Needs done | W1.3 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W2.1`. Commit footer `Refs: W2.1`.

#### 64. W2.2 — Notification matrix, SMS adapter, push placeholder

| | |
| --- | --- |
| Prompt file | `docs/prompts/W2.2-notification-matrix-sms.md` |
| Model | Sonnet |
| Needs done | W2.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W2.2`. Commit footer `Refs: W2.2`.

#### 65. W3.1 — Payees and payment channels ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W3.1-payees-channels.md` |
| Model | Opus if available |
| Needs done | W2.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W3.1`. Commit footer `Refs: W3.1`.

#### 66. W3.2 — Refunds, reconciliation, day-close, revenue from payments ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W3.2-finance-operations.md` |
| Model | Opus if available |
| Needs done | W3.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W3.2`. Commit footer `Refs: W3.2`.

#### 67. W4.1 — Manufacturer portal: licence, capacities, models, chassis batches

| | |
| --- | --- |
| Prompt file | `docs/prompts/W4.1-manufacturer-portal.md` |
| Model | Sonnet |
| Needs done | W3.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W4.1`. Commit footer `Refs: W4.1`.

#### 68. W4.2 — Chassis approval: DSCC verification, CRO approval

| | |
| --- | --- |
| Prompt file | `docs/prompts/W4.2-chassis-approval.md` |
| Model | Sonnet |
| Needs done | W4.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W4.2`. Commit footer `Refs: W4.2`.

#### 69. W5.1 — Workflow engine for the new flow: statuses, stages, tracker, checks, routing ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W5.1-workflow-engine-new-flow.md` |
| Model | Opus if available |
| Needs done | W4.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W5.1`. Commit footer `Refs: W5.1`.

#### 70. W5.2 — Buy Form: online, counter, pay order, legacy

| | |
| --- | --- |
| Prompt file | `docs/prompts/W5.2-buy-form.md` |
| Model | Sonnet |
| Needs done | W5.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W5.2`. Commit footer `Refs: W5.2`.

#### 71. W5.3 — Form-1 (Schedule I) application and Bangla PDF

| | |
| --- | --- |
| Prompt file | `docs/prompts/W5.3-form1-application.md` |
| Model | Sonnet |
| Needs done | W5.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W5.3`. Commit footer `Refs: W5.3`.

#### 72. W6.1 — Police divisions, routing, inspection slots and booking

| | |
| --- | --- |
| Prompt file | `docs/prompts/W6.1-police-routing-booking.md` |
| Model | Sonnet |
| Needs done | W5.3 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W6.1`. Commit footer `Refs: W6.1`.

#### 73. W6.2 — Inspection, countersign and Form-4 PDF ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W6.2-inspection-countersign-form4.md` |
| Model | Opus if available |
| Needs done | W6.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W6.2`. Commit footer `Refs: W6.2`.

#### 74. W6.3 — Fitness renewal, police dashboard and map

| | |
| --- | --- |
| Prompt file | `docs/prompts/W6.3-fitness-renewal-police-views.md` |
| Model | Sonnet |
| Needs done | W6.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W6.3`. Commit footer `Refs: W6.3`.

#### 75. W7.1 — Registration fee, DSCC verification and CRO decision ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W7.1-registration-fee-dscc-decision.md` |
| Model | Opus if available |
| Needs done | W6.3 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W7.1`. Commit footer `Refs: W7.1`.

#### 76. W7.2 — Issuance, Form-3 plate template and OTP handover

| | |
| --- | --- |
| Prompt file | `docs/prompts/W7.2-issuance-collection-otp.md` |
| Model | Sonnet |
| Needs done | W7.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W7.2`. Commit footer `Refs: W7.2`.

#### 77. W8.1 — Services: owner data, vehicle data, transfer, driver change

| | |
| --- | --- |
| Prompt file | `docs/prompts/W8.1-services-after-registration.md` |
| Model | Sonnet |
| Needs done | W7.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W8.1`. Commit footer `Refs: W8.1`.

#### 78. W8.2 — Yearly renewal fee, dues on profiles, suspend/cancel

| | |
| --- | --- |
| Prompt file | `docs/prompts/W8.2-renewals-registration-actions.md` |
| Model | Sonnet |
| Needs done | W8.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W8.2`. Commit footer `Refs: W8.2`.

#### 79. W9.1 — Garage management (admin)

| | |
| --- | --- |
| Prompt file | `docs/prompts/W9.1-garage-management.md` |
| Model | Sonnet |
| Needs done | W8.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W9.1`. Commit footer `Refs: W9.1`.

#### 80. W9.2 — Driver licence management

| | |
| --- | --- |
| Prompt file | `docs/prompts/W9.2-driver-licence-management.md` |
| Model | Sonnet |
| Needs done | W9.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W9.2`. Commit footer `Refs: W9.2`.

#### 81. W10.1 — Enforcement: Rule 19 cases, evidence, fines ★ review required

| | |
| --- | --- |
| Prompt file | `docs/prompts/W10.1-enforcement-cases.md` |
| Model | Opus if available |
| Needs done | W9.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W10.1`. Commit footer `Refs: W10.1`.

#### 82. W10.2 — Accidents to DSCC, violation history on profiles

| | |
| --- | --- |
| Prompt file | `docs/prompts/W10.2-accidents-violation-history.md` |
| Model | Sonnet |
| Needs done | W10.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W10.2`. Commit footer `Refs: W10.2`.

#### 83. W11.1 — Reports and dynamic report builder

| | |
| --- | --- |
| Prompt file | `docs/prompts/W11.1-reports-builder.md` |
| Model | Sonnet |
| Needs done | W10.2 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W11.1`. Commit footer `Refs: W11.1`.

#### 84. W12.1 — New demo data and demo script

| | |
| --- | --- |
| Prompt file | `docs/prompts/W12.1-demo-data.md` |
| Model | Sonnet |
| Needs done | W11.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W12.1`. Commit footer `Refs: W12.1`.

#### 85. W12.2 — Full end-to-end check and audit

| | |
| --- | --- |
| Prompt file | `docs/prompts/W12.2-full-e2e-audit.md` |
| Model | Sonnet |
| Needs done | W12.1 |
| Extra instruction | Follow docs/REVISION_W.md; reuse existing code. |
| Say no to | Rebuilding what exists; hard-coded fees; skipping tests. |
| You check | Do the Manual test section of the prompt. |

```bash
# commands you can run yourself after Message 3
make migrate
make test-be && make test-fe
make e2e
make ci
```

In Messages 1–5 use `W12.2`. Commit footer `Refs: W12.2`.


---

## Part D — What to bring back to the chat with me

After each phase, paste the sub-phase reports or a short note of deviations, new ADRs, items pending from DSCC, and anything later prompts must account for. I'll adjust the remaining prompts before you run them.

## Part E — Daily rhythm

| When | Do |
| --- | --- |
| Start of day | `git status` clean; read `TODO.md`; next sub-phase from Part C; `/clear` |
| During | Messages 1–5 (Part B); one sub-phase per session |
| End of day | If a sub-phase is half done, ask Claude Code to summarise what remains and note it in `TODO.md` Follow-ups (commit only if tests are green) |
| End of phase | Phase exit message (Part B) → tag `phase-<n>` → send me the reports |
| Before DSCC meetings | `make demo-reset`, rehearse `docs/demo/DEMO_SCRIPT.md` |
