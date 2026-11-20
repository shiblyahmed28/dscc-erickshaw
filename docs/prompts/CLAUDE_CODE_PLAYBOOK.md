# Claude Code playbook — building the DSCC E-Rickshaw system phase by phase

This is the operating manual for you (the human lead) and Claude Code. It says **exactly what to type**, **when**, and **what to check** for every one of the 40 sub-phases. The prompts in `docs/prompts/` describe *what* to build; this playbook describes *how to drive Claude Code* through them. For free/other models, use the chunk tables in `HOW_TO_USE.md` instead of the single kickoff.

---

## Part A — One-time setup (do this once)

1. **Install:** Git, Docker Desktop (or Docker Engine + Compose v2), Node 22 LTS, Python 3.12, `pre-commit`, GitHub CLI (`gh`, optional), and Claude Code (follow Anthropic's current install instructions).
2. **Create the repository:**
   ```bash
   unzip dscc-erickshaw-docs.zip && cd dscc-erickshaw
   git init -b main
   git add . && git commit -m "docs: initial documentation pack"
   gh repo create dscc-erickshaw --private --source . --push     # or create on github.com and push
   ```
3. **Gmail for email codes:** dedicated project account → 2-Step Verification on → App passwords → create one → keep it for `.env` (P0.1 creates `.env`). Never paste it into the chat.
4. **Phone ready:** an authenticator app (Google Authenticator/Aegis) for staff TOTP; later (P6.1) the mkcert root certificate for local HTTPS.
5. **Start Claude Code in the repo:**
   ```bash
   cd dscc-erickshaw
   claude
   ```
   Claude Code automatically loads `CLAUDE.md`, which imports `AGENTS.md` (the rules). You don't need `/init`.
6. **Useful Claude Code controls:** `Shift+Tab` toggles **plan mode** (Claude plans without editing files) · `/clear` starts a fresh context · `/compact` shrinks a long session · `/model` switches model (Sonnet/Opus if your plan has it) · `Esc` interrupts. When Claude asks permission to run commands, allow `docker compose`, `make`, `git`, `npm`, `pip`, `pytest`; **deny** anything that deletes volumes, drops databases or rewrites git history unless you asked for it.

---

## Part B — The standard loop (every sub-phase)

```
1 branch → 2 new session + plan mode → 3 KICKOFF → 4 review plan → 5 APPROVE → 6 build
→ 7 VERIFY → 8 DOCS+COMMIT → 9 REPORT → 10 you check → 11 (REVIEW session) → 12 merge → 13 next
```

### Step 1 — create the branch (in your terminal)
```bash
git checkout main && git pull
git checkout -b <branch-name-from-the-tables-below>
```

### Step 2 — fresh session in plan mode
In Claude Code type `/clear` (or start `claude` again), choose the model with `/model`, press `Shift+Tab` until it shows **plan mode**.

### Step 3 — KICKOFF (paste; replace `<ID>`, `<FILE>`, and the extra line)
```
We are starting sub-phase <ID> of the DSCC E-Rickshaw project.

1. Read CLAUDE.md, AGENTS.md, TODO.md, and docs/prompts/<FILE> in full,
   plus every file listed in its "Read first" section.
2. Confirm we are on branch <branch> and that its dependencies are merged into main
   (check git log). Tell me if anything is missing.
3. Give me your plan: the files you will create or change, in order, the migrations,
   the tests you will write, and anything unclear or conflicting with the docs.
   Do not write any files until I approve.

Extra for this sub-phase: <EXTRA LINE FROM THE TABLE>

Follow the prompt exactly and stay inside its scope.
```

### Step 4 — review the plan (you)
Check: only files in the prompt's scope · migrations named and listed · tests named · no new dependency without a reason · open questions answered. If something is off, reply e.g. `Remove X — it's P3.2 scope. Add tests for Y. Then show the plan again.`

### Step 5 — APPROVE (switch plan mode off with Shift+Tab, then paste)
```
Plan approved. Implement it step by step, committing after each logical step with
conventional commit messages ending in "Refs: <ID>". Run the relevant tests after
each step. If you hit a decision not covered by the docs, stop and ask me.
```

### Step 6 — while it builds
Answer its questions. If it proposes skipping tests, deleting a check, hard-coding a fee/limit, or touching another sub-phase's scope, say **no** and point to `AGENTS.md` §5.

### Step 7 — VERIFY (paste)
```
Now run every command in section 8 ("Verify") of docs/prompts/<FILE>, plus the
"Done when" checks you can perform yourself. Paste the real outputs (not a summary).
Fix anything red, then run them again. Tell me which "Done when" items need me.
```

### Step 8 — DOCS + COMMIT (paste)
```
Update the docs listed in section 9 of the prompt (TODO.md ticks, CHANGELOG.md entry,
DATABASE.md / API.md / RBAC.md / BUSINESS_RULES.md / DECISIONS.md where facts changed).
Then make sure `make ci` is green and everything is committed. Do not merge to main.
```

### Step 9 — REPORT (paste)
```
Give me the final report in the CLAUDE.md format: what was built, files by area,
migrations, commands run with results, deviations from the prompt, gaps, and next sub-phase.
```
Save the report (copy into `docs/reports/<ID>.md` or keep it for the chat with me).

### Step 10 — you check
Run the commands in the sub-phase table below and do the **human checks**. If something fails, use the FIX message.

### Step 11 — REVIEW session (mandatory where marked ★, recommended elsewhere)
`/clear` (better: a different model via `/model`, or another tool), then paste:
```
Review branch <branch> against main. Do not change any code.
Read AGENTS.md §4–5, docs/TESTING.md §6, and docs/prompts/<FILE>
(plus the "Extra review points" for this phase in docs/prompts/HOW_TO_USE.md).
Report, ranked by severity with file:line:
1) scope violations, 2) hard-rule violations (regulated values in code, missing zone
scope, missing audit, missing transaction/lock, PII leaks), 3) missing or weak tests,
4) bn/en string gaps, 5) risks for later phases.
```
Then give the findings to a build session:
```
Fix review findings 1–N below on branch <branch>. Keep scope. Re-run section 8
of the prompt and paste outputs.
<paste findings>
```

### Step 12 — merge (terminal)
```bash
git checkout main && git pull
git merge --no-ff <branch> -m "merge: <ID> <name>"
git push
```
(With branch protection from P0.5: push the branch, open a PR, wait for green checks, merge on GitHub.)

### Step 13 — next
Go to the next sub-phase in the tables. At the end of each phase, run its **exit check** in `HOW_TO_USE.md`.

### Recovery messages
**Session got long / confused**
```
Stop. Summarise what is done and what remains for <ID> in 10 lines,
commit the current work, then I will start a fresh session.
```
then `/clear` and:
```
Continue sub-phase <ID>. Read CLAUDE.md, AGENTS.md, TODO.md, docs/prompts/<FILE>,
`git log --oneline -20` and `git status`. Tell me what is done and what remains,
then continue with the remaining steps only.
```
**Same error three times**
```
Stop changing code. Read the error below and the related files, explain the root
cause and two possible fixes with trade-offs. Wait for my choice.
<paste error>
```
**It wants to weaken a test / check**
```
No. AGENTS.md hard rule 14: fix the code, not the test. Show me why the test fails.
```
**Decision needed that isn't in the docs**
```
Decision: <your answer>. Record it in docs/DECISIONS.md as a new ADR (context, decision,
consequences) and continue.
```

---

## Part C — Phase by phase


### Phase 0 — Foundation

Goal: a running stack with login (staff TOTP, citizen email code), bilingual themed shells and CI. **Exit:** `HOW_TO_USE.md` §6.6.

#### P0.1 — Repository & Docker stack

| | |
| --- | --- |
| Prompt | `docs/prompts/P0.1-repo-docker.md` |
| Branch | `p0.1-repo-docker` |
| Model | Sonnet |
| Needs merged | nothing (docs committed on main) |
| Extra line for KICKOFF | Infrastructure only: no Django or React code. Pin every image tag and verify each tag exists. |
| Watch for (say no) | Using `latest` tags; trying to create Django/React files; removing a health check to make it 'pass'. |
| You check | Keycloak console opens at :8081; test mail visible in Mailpit (:8025); then set `EMAIL_MODE=gmail` + app password in `.env` and run `make mail-test TO=<you>` once. |

```bash
# your verification after Claude's report
cp .env.example .env
make config
make up && make ps
make smoke
make mail-test
```

Kickoff shortcut: `<ID>` = `P0.1`, `<FILE>` = `P0.1-repo-docker.md`, `<branch>` = `p0.1-repo-docker`.

#### P0.2 — Backend skeleton

| | |
| --- | --- |
| Prompt | `docs/prompts/P0.2-backend-skeleton.md` |
| Branch | `p0.2-backend-skeleton` |
| Model | Sonnet |
| Needs merged | P0.1 |
| Extra line for KICKOFF | Create `AUTH_USER_MODEL='iam.User'` before the first migration. No domain models besides the minimal user. |
| Watch for (say no) | Running `migrate` before the custom user exists; auto-migrating in the entrypoint. |
| You check | `/api/docs/` loads; `make createsuperuser` then log in at `/admin/`. |

```bash
# your verification after Claude's report
COMPOSE_PROFILES=backend make up
make migrate
make test-be && make lint
curl -s localhost:8080/api/v1/health/ | jq
```

Kickoff shortcut: `<ID>` = `P0.2`, `<FILE>` = `P0.2-backend-skeleton.md`, `<branch>` = `p0.2-backend-skeleton`.

#### P0.3 — Frontend shell

| | |
| --- | --- |
| Prompt | `docs/prompts/P0.3-frontend-shell.md` |
| Branch | `p0.3-frontend-shell` |
| Model | Sonnet |
| Needs merged | P0.1 (parallel with P0.2) |
| Extra line for KICKOFF | Match `docs/design/dscc-dashboard.html` for layout and tokens. Every string through i18n, both languages. |
| Watch for (say no) | Hard-coded colours or text; Google Fonts loaded at runtime; deep links 404ing in Vite. |
| You check | Open `/officer/` at desktop and phone width; switch বাং/EN and the three themes; reload keeps both. |

```bash
# your verification after Claude's report
make up
make test-fe && make lint
docker compose exec frontend npm run build
make e2e
```

Kickoff shortcut: `<ID>` = `P0.3`, `<FILE>` = `P0.3-frontend-shell.md`, `<branch>` = `p0.3-frontend-shell`.

#### P0.4 — Keycloak & authentication ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P0.4-keycloak-auth.md` |
| Branch | `p0.4-keycloak-auth` |
| Model | Opus if available |
| Needs merged | P0.2 and P0.3 |
| Extra line for KICKOFF | Citizen login = email + one-time code via the community email-OTP provider; pin Keycloak to the provider's target version. If passwordless citizen login cannot work with it, STOP and report before writing any custom SPI. |
| Watch for (say no) | Secrets in the realm JSON; Direct Access Grants enabled; skipping TOTP for real staff. |
| You check | Log in as `officer@dscc.local` and enrol TOTP with your phone; register a citizen and use the emailed code (Mailpit, then Gmail); try 5 wrong passwords; log out. |

```bash
# your verification after Claude's report
make nuke && make up && make migrate && make seed-dev-users
make kc-config
make test && make e2e && make smoke
```

Kickoff shortcut: `<ID>` = `P0.4`, `<FILE>` = `P0.4-keycloak-auth.md`, `<branch>` = `p0.4-keycloak-auth`.

#### P0.5 — CI & quality gates

| | |
| --- | --- |
| Prompt | `docs/prompts/P0.5-ci-quality-gates.md` |
| Branch | `p0.5-ci` |
| Model | Sonnet |
| Needs merged | P0.2–P0.4 |
| Extra line for KICKOFF | Local `make ci` must run the same checks as GitHub Actions. Never lower a coverage gate. |
| Watch for (say no) | Workflows that call different commands than the Makefile; unpinned third-party actions. |
| You check | Push the branch, open a PR on GitHub, see all checks green; set branch protection on `main` (README instructions). |

```bash
# your verification after Claude's report
make ci
docker run --rm -v "$PWD":/repo -w /repo rhysd/actionlint:latest
```

Kickoff shortcut: `<ID>` = `P0.5`, `<FILE>` = `P0.5-ci-quality-gates.md`, `<branch>` = `p0.5-ci`.


### Phase 1 — Core framework & masters

Goal: shared machinery (rules, calendar, numbering, files, audit), RBAC with custom roles and zone scope, geography, fees/rules admin. **Exit:** §7.5.

#### P1.1 — Core framework

| | |
| --- | --- |
| Prompt | `docs/prompts/P1.1-core-framework.md` |
| Branch | `p1.1-core-framework` |
| Model | Sonnet |
| Needs merged | Phase 0 |
| Extra line for KICKOFF | Regulated values only through `core_regulatory_rule`; seed REG_VALIDITY_YEARS as two versions (5 then 12 from 2026-11-01). Do not invent holiday dates. |
| Watch for (say no) | Magic numbers in code; audit rows containing PII; non-reversible migrations. |
| You check | Check the loaded 2026 holidays against the official government list and add missing ones; upload a PDF on `/officer/dev/upload` and find it in the Audit log. |

```bash
# your verification after Claude's report
make migrate && make seed && make seed
make test && make lint && make ci
```

Kickoff shortcut: `<ID>` = `P1.1`, `<FILE>` = `P1.1-core-framework.md`, `<branch>` = `p1.1-core-framework`.

#### P1.2 — Identity & access ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P1.2-identity-access.md` |
| Branch | `p1.2-identity-access` |
| Model | Opus if available |
| Needs merged | P1.1 |
| Extra line for KICKOFF | Every viewset declares a permission map; missing mapping = deny. Out-of-scope records return 404. |
| Watch for (say no) | Permission checks only in the UI; caching access without invalidation; admin able to lock themselves out. |
| You check | Create a custom role + user in the UI, log in as that user in a private window, confirm menu/403/disable work. |

```bash
# your verification after Claude's report
make migrate && make seed && make seed-dev-users
make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P1.2`, `<FILE>` = `P1.2-identity-access.md`, `<branch>` = `p1.2-identity-access`.

#### P1.3 — Geo masters

| | |
| --- | --- |
| Prompt | `docs/prompts/P1.3-geo-masters.md` |
| Branch | `p1.3-geo-masters` |
| Model | Sonnet |
| Needs merged | P1.2 |
| Extra line for KICKOFF | All geography is SAMPLE until DSCC provides official data; zone boundary = union of its wards. |
| Watch for (say no) | Invented ward names presented as official; colours failing the white-text contrast check. |
| You check | Change a zone colour (contrast check), move 3 wards between zones, see the map update. |

```bash
# your verification after Claude's report
make migrate && make seed
make test && make ci
curl -s localhost:8080/api/v1/public/zones/ | jq
```

Kickoff shortcut: `<ID>` = `P1.3`, `<FILE>` = `P1.3-geo-masters.md`, `<branch>` = `p1.3-geo-masters`.

#### P1.4 — Rules, fees & calendar admin

| | |
| --- | --- |
| Prompt | `docs/prompts/P1.4-rules-fees-calendar.md` |
| Branch | `p1.4-rules-fees-calendar` |
| Model | Sonnet |
| Needs merged | P1.1, P1.2 |
| Extra line for KICKOFF | Never edit an effective row in place: change = new version from a date. Fees from Schedule II; four DSCC-pending fees inactive. |
| Watch for (say no) | Float money; back-dating without super_admin + reason. |
| You check | Change REG_2P from next month and confirm today's quote is unchanged; flip NID limit WARN↔BLOCK; mark a holiday. |

```bash
# your verification after Claude's report
make migrate && make seed
make test && make ci
```

Kickoff shortcut: `<ID>` = `P1.4`, `<FILE>` = `P1.4-rules-fees-calendar.md`, `<branch>` = `p1.4-rules-fees-calendar`.


### Phase 2 — Registry

Goal: persons (NID-protected), vehicles, garages, driver shifts, the counter wizard, and 360° profiles. **Exit:** §8.5.

#### P2.1 — Person registry ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P2.1-person-registry.md` |
| Branch | `p2.1-person-registry` |
| Model | Opus if available |
| Needs merged | Phase 1 |
| Extra line for KICKOFF | NID: encrypt + HMAC hash + last 4 only; never log it; reveal requires permission + reason + audit. Test data NIDs start with 999. |
| Watch for (say no) | Plain NIDs in logs, fixtures, URLs or error messages; changing the pepper. |
| You check | Create a person with a Bangla-digit NID; create again (409); reveal with reason; check the Audit log. |

```bash
# your verification after Claude's report
make migrate && make test && make ci
make psql  # select nid_last4, length(nid_encrypted) from person_person limit 3;
```

Kickoff shortcut: `<ID>` = `P2.1`, `<FILE>` = `P2.1-person-registry.md`, `<branch>` = `p2.1-person-registry`.

#### P2.2 — Vehicles, ownership, garages & assignments

| | |
| --- | --- |
| Prompt | `docs/prompts/P2.2-vehicles-garages.md` |
| Branch | `p2.2-vehicles-garages` |
| Model | Sonnet |
| Needs merged | P2.1 |
| Extra line for KICKOFF | Use DB exclusion constraints for ownership, driver shifts and primary garage, with tests that hit the database. |
| Watch for (say no) | Overlap checks only in Python; chassis/motor not normalised before the unique check. |
| You check | Assign DAY + NIGHT drivers, try a second DAY (refused); place a garage on the map and check the ward. |

```bash
# your verification after Claude's report
make migrate && make test && make ci
```

Kickoff shortcut: `<ID>` = `P2.2`, `<FILE>` = `P2.2-vehicles-garages.md`, `<branch>` = `p2.2-vehicles-garages`.

#### P2.3 — Assisted entry wizard

| | |
| --- | --- |
| Prompt | `docs/prompts/P2.3-assisted-entry-wizard.md` |
| Branch | `p2.3-assisted-entry` |
| Model | Sonnet (Opus for submit transaction) |
| Needs merged | P2.2 (parallel with P2.4) |
| Extra line for KICKOFF | Persons/vehicles are created only on submit, in one transaction. Reuse P2.1/P2.2 services; no duplicated logic. |
| Watch for (say no) | Half-created records from abandoned drafts; SLA computed in calendar days instead of working days. |
| You check | Walk the whole wizard as `operator@dscc.local`; leave half-way and resume; check the SLA date. |

```bash
# your verification after Claude's report
make migrate && make seed-dev-users
make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P2.3`, `<FILE>` = `P2.3-assisted-entry-wizard.md`, `<branch>` = `p2.3-assisted-entry`.

#### P2.4 — Profiles & timeline

| | |
| --- | --- |
| Prompt | `docs/prompts/P2.4-profiles-360.md` |
| Branch | `p2.4-profiles` |
| Model | Sonnet |
| Needs merged | P2.2 (P2.3 recommended) |
| Extra line for KICKOFF | Freeze the profile payload field names (contract for later phases); not-yet-available sections return null. |
| Watch for (say no) | Profiles leaking out-of-scope vehicles; broken Bangla in the driver card PDF. |
| You check | Open the 3 profiles for the wizard's application; print one; check the driver card PDF Bangla carefully. |

```bash
# your verification after Claude's report
make test && make ci
```

Kickoff shortcut: `<ID>` = `P2.4`, `<FILE>` = `P2.4-profiles-360.md`, `<branch>` = `p2.4-profiles`.


### Phase 3 — Applications & approval

Goal: citizen applications, approval engine, fitness, plate/QR/Blue Book issuance, limits and appeals, notifications. Go slower here. **Exit:** §9.5.

#### P3.1 — Citizen apply & track

| | |
| --- | --- |
| Prompt | `docs/prompts/P3.1-citizen-apply-track.md` |
| Branch | `p3.1-citizen-apply` |
| Model | Sonnet |
| Needs merged | Phase 2 |
| Extra line for KICKOFF | Reuse the P2.3 submit services (channel ONLINE). Citizen NID linking refusals must use one neutral message. |
| Watch for (say no) | Citizen endpoints without object-level checks; revealing whether an NID exists. |
| You check | Do the whole citizen journey on your phone (use the LAN IP); try linking someone else's NID. |

```bash
# your verification after Claude's report
make migrate && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P3.1`, `<FILE>` = `P3.1-citizen-apply-track.md`, `<branch>` = `p3.1-citizen-apply`.

#### P3.2 — Approval engine ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P3.2-approval-engine.md` |
| Branch | `p3.2-approval-engine` |
| Model | Opus if available |
| Needs merged | P3.1 |
| Extra line for KICKOFF | Snapshot policy steps per application. All task actions under `select_for_update` on the application. Events via `core.events` on commit. |
| Watch for (say no) | Two approvers both completing the same task; editing a policy changing running applications. |
| You check | Run one application through Reviewer → Inspector → Traffic → Approver; return/resubmit; clarification; escalate. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P3.2`, `<FILE>` = `P3.2-approval-engine.md`, `<branch>` = `p3.2-approval-engine`.

#### P3.3 — Fitness & inspection

| | |
| --- | --- |
| Prompt | `docs/prompts/P3.3-fitness-inspection.md` |
| Branch | `p3.3-fitness` |
| Model | Sonnet |
| Needs merged | P3.2 |
| Extra line for KICKOFF | Limits (horn 40 dB, speed 25 km/h) read from rules at inspection time and stored on the result. |
| Watch for (say no) | Inspector able to override a measured failure; certificate valid before countersign. |
| You check | Pass and fail inspections; countersign from the Traffic task; open both PDFs. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make ci
```

Kickoff shortcut: `<ID>` = `P3.3`, `<FILE>` = `P3.3-fitness-inspection.md`, `<branch>` = `p3.3-fitness`.

#### P3.4 — Registration issuance ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P3.4-registration-issuance.md` |
| Branch | `p3.4-issuance` |
| Model | Opus if available |
| Needs merged | P3.3 |
| Extra line for KICKOFF | Issue registration atomically under locks; generate PDFs after commit; QR = token + Ed25519 signature. |
| Watch for (say no) | Duplicate plate serials under concurrency; PDF errors rolling back registrations. |
| You check | View the plate PDF, scan its QR with your phone, tamper the `s=` value and see invalid signature; read the Blue Book. |

```bash
# your verification after Claude's report
make migrate && make test && make ci
```

Kickoff shortcut: `<ID>` = `P3.4`, `<FILE>` = `P3.4-registration-issuance.md`, `<branch>` = `p3.4-issuance`.

#### P3.5 — Limits, rejection, appeals, other types ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P3.5-limits-rejection-appeals.md` |
| Branch | `p3.5-limits-appeals` |
| Model | Opus if available |
| Needs merged | P3.4 |
| Extra line for KICKOFF | NID limit and zone quota re-checked under row locks at issuance, with thread-based tests. |
| Watch for (say no) | Counting rules duplicated in several places; appeals decided by same-rank users. |
| You check | 6th vehicle with WARN then BLOCK; reject → letter → appeal → overturn; transfer; cancel. |

```bash
# your verification after Claude's report
make migrate && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P3.5`, `<FILE>` = `P3.5-limits-rejection-appeals.md`, `<branch>` = `p3.5-limits-appeals`.

#### P3.6 — Notifications

| | |
| --- | --- |
| Prompt | `docs/prompts/P3.6-notifications.md` |
| Branch | `p3.6-notifications` |
| Model | Sonnet |
| Needs merged | P3.2 (P3.5 recommended) |
| Extra line for KICKOFF | Recipients' language; no NID in any message; Gmail rate guard; retries with dedup key. |
| Watch for (say no) | Emails sent synchronously in requests; templates missing one language. |
| You check | Watch Mailpit during a full application run; once with `EMAIL_MODE=gmail` to your inbox; check Bangla text. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P3.6`, `<FILE>` = `P3.6-notifications.md`, `<branch>` = `p3.6-notifications`.


### Phase 4 — Revenue

Goal: invoices and yearly renewals, payments on every channel (mock first), reconciliation and refunds. **Exit:** §10.5. Ask DSCC for merchant accounts now.

#### P4.1 — Invoices, dues & annual cycles

| | |
| --- | --- |
| Prompt | `docs/prompts/P4.1-invoices-annual-cycles.md` |
| Branch | `p4.1-invoices-cycles` |
| Model | Sonnet (Opus for cycles) |
| Needs merged | Phase 3 |
| Extra line for KICKOFF | Registration fee is invoiced with the application (Rule 4(2)(c)). Add `make simulate-days` for time travel. |
| Watch for (say no) | Fee amounts recomputed on old invoices; cycles beyond economic life. |
| You check | Read one invoice PDF (Bangla amount in words); watch a vehicle go OVERDUE then eligible again after paying. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make ci
make simulate-days DAYS=320
```

Kickoff shortcut: `<ID>` = `P4.1`, `<FILE>` = `P4.1-invoices-annual-cycles.md`, `<branch>` = `p4.1-invoices-cycles`.

#### P4.2 — Payment channels ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P4.2-payment-channels.md` |
| Branch | `p4.2-payments` |
| Model | Opus if available |
| Needs merged | P4.1 |
| Extra line for KICKOFF | Real gateway adapters only from official provider docs; anything unverified marked TODO(PAYMENT-DOCS) and disabled. Mark paid only after query() confirms. |
| Watch for (say no) | Guessed endpoints/fields; float money; double application on duplicate callbacks. |
| You check | Pay through every mock channel with Success/Fail/Cancel/Delay; counter cash; bank slip; reverse one payment. |

```bash
# your verification after Claude's report
make migrate && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P4.2`, `<FILE>` = `P4.2-payment-channels.md`, `<branch>` = `p4.2-payments`.

#### P4.3 — Finance operations

| | |
| --- | --- |
| Prompt | `docs/prompts/P4.3-finance-operations.md` |
| Branch | `p4.3-finance-ops` |
| Model | Sonnet |
| Needs merged | P4.2 |
| Extra line for KICKOFF | Maker/checker for missing payments and refunds; revenue = SUCCESS minus REVERSED; fiscal year Jul–Jun. |
| Watch for (say no) | Same user able to decide and record a refund. |
| You check | Reconcile a mock statement; resolve 2 mismatches; refund with two different users; close a counter day. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make ci
make mock-statement CHANNEL=bkash DATE=$(date +%F)
```

Kickoff shortcut: `<ID>` = `P4.3`, `<FILE>` = `P4.3-finance-operations.md`, `<branch>` = `p4.3-finance-ops`.


### Phase 5 — Insight (demo milestone)

Goal: KPI layer, dashboard, map, reports, demo data. **Order:** P5.1 → (P5.2 ‖ P5.3 ‖ P5.4) → **P6.1** → P5.5. **Exit (M1 demo):** §11.5.

#### P5.1 — Status view & KPI layer ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P5.1-status-kpi-layer.md` |
| Branch | `p5.1-kpi-layer` |
| Model | Opus if available |
| Needs merged | Phase 4 |
| Extra line for KICKOFF | SQL view must give the same eligibility as `fleet/eligibility.py` (parity test). 'Operating now' always labelled observed. |
| Watch for (say no) | Pages computing their own KPIs; un-scoped queries in selectors. |
| You check | Read `/reports/questions/` for today and for Zone গ this month; check numbers make sense. |

```bash
# your verification after Claude's report
make migrate && make test && make ci
make refresh-kpis
```

Kickoff shortcut: `<ID>` = `P5.1`, `<FILE>` = `P5.1-status-kpi-layer.md`, `<branch>` = `p5.1-kpi-layer`.

#### P5.2 — Admin & zone dashboards

| | |
| --- | --- |
| Prompt | `docs/prompts/P5.2-admin-dashboard.md` |
| Branch | `p5.2-dashboard` |
| Model | Sonnet |
| Needs merged | P5.1 (parallel with P5.3/P5.4) |
| Extra line for KICKOFF | Match the mockup; every tile drills down; filters in the URL; numbers only from P5.1 endpoints. |
| Watch for (say no) | Charts ignoring theme/language; tiles visible without permission. |
| You check | Compare with the mockup in 3 themes × 2 languages; click every tile. |

```bash
# your verification after Claude's report
make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P5.2`, `<FILE>` = `P5.2-admin-dashboard.md`, `<branch>` = `p5.2-dashboard`.

#### P5.3 — Map view

| | |
| --- | --- |
| Prompt | `docs/prompts/P5.3-map-view.md` |
| Branch | `p5.3-map` |
| Model | Sonnet |
| Needs merged | P5.1 |
| Extra line for KICKOFF | Tiles only from `VITE_MAP_TILE_URL`; GeoJSON simplified by zoom and cached; scope on counts and garages. |
| Watch for (say no) | Raw scan points sent to the browser; hard-coded tile host. |
| You check | Toggle every layer; click a zone and a garage; search a plate; try on your phone. |

```bash
# your verification after Claude's report
make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P5.3`, `<FILE>` = `P5.3-map-view.md`, `<branch>` = `p5.3-map`.

#### P5.4 — Reports

| | |
| --- | --- |
| Prompt | `docs/prompts/P5.4-reports.md` |
| Branch | `p5.4-reports` |
| Model | Sonnet |
| Needs merged | P5.1 |
| Extra line for KICKOFF | Async exports with expiry; emails carry links, never attachments; Bangla in PDF, Excel and CSV. |
| Watch for (say no) | Exports bypassing scope; huge exports in the request thread. |
| You check | Export one report in PDF, Excel, CSV and open each. |

```bash
# your verification after Claude's report
make test && make ci
```

Kickoff shortcut: `<ID>` = `P5.4`, `<FILE>` = `P5.4-reports.md`, `<branch>` = `p5.4-reports`.

#### P6.1 — QR scan & verify (run before P5.5)

| | |
| --- | --- |
| Prompt | `docs/prompts/P6.1-scan-verify.md` |
| Branch | `p6.1-scan-verify` |
| Model | Sonnet (Opus for offline sync) |
| Needs merged | P3.4, P5.1 |
| Extra line for KICKOFF | Public verify shows no personal data beyond initials. Field app works offline with signature check; server recomputes results. Add `make dev-https` for phone testing. |
| Watch for (say no) | Trusting client-side scan results; camera tested only on localhost. |
| You check | Scan a plate with your phone camera (verify page) and with the field app; airplane-mode test. |

```bash
# your verification after Claude's report
make migrate && make test && make e2e && make ci
make dev-https
```

Kickoff shortcut: `<ID>` = `P6.1`, `<FILE>` = `P6.1-scan-verify.md`, `<branch>` = `p6.1-scan-verify`.

#### P5.5 — Demo data & demo script

| | |
| --- | --- |
| Prompt | `docs/prompts/P5.5-demo-data.md` |
| Branch | `p5.5-demo` |
| Model | Sonnet |
| Needs merged | P5.2–P5.4 (+ P6.1) |
| Extra line for KICKOFF | Build demo data through real services with time travel; only 999-prefix NIDs; demo exemptions only in DEMO_MODE. |
| Watch for (say no) | Raw inserts skipping audit/numbering; demo data mixed into a real database. |
| You check | Rehearse `docs/demo/DEMO_SCRIPT.md` twice on the presentation machine, timing it. |

```bash
# your verification after Claude's report
make demo-reset && make demo-check
make test && make ci
```

Kickoff shortcut: `<ID>` = `P5.5`, `<FILE>` = `P5.5-demo-data.md`, `<branch>` = `p5.5-demo`.


### Phase 6 — Field & enforcement

Goal: QR scan/verify (already done before P5.5), enforcement, complaints and accidents. **Exit:** §12.5. Ask DSCC for fine amounts.

#### P6.2 — Enforcement ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P6.2-enforcement.md` |
| Branch | `p6.2-enforcement` |
| Model | Opus if available |
| Needs merged | P6.1 |
| Extra line for KICKOFF | Fine amounts are configurable (none in the Gazette). Evidence append-only with SHA-256. No automatic penalties. |
| Watch for (say no) | Deleting evidence; actions without legal_ref/audit; appeal overturn not reversing effects. |
| You check | Record a violation from the field app; confirm; fine → pay; suspend → QR shows SUSPENDED; appeal overturn. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P6.2`, `<FILE>` = `P6.2-enforcement.md`, `<branch>` = `p6.2-enforcement`.

#### P6.3 — Complaints & accidents

| | |
| --- | --- |
| Prompt | `docs/prompts/P6.3-complaints-accidents.md` |
| Branch | `p6.3-complaints-accidents` |
| Model | Sonnet |
| Needs merged | P6.2 |
| Extra line for KICKOFF | Public complaints need an email code; complainant contact visible only to `case.manage`. |
| Watch for (say no) | Public status page showing internal notes or officer names. |
| You check | File a complaint from a plate's verify page on your phone; check the status page; record an accident. |

```bash
# your verification after Claude's report
make migrate && make seed && make test && make e2e && make ci
```

Kickoff shortcut: `<ID>` = `P6.3`, `<FILE>` = `P6.3-complaints-accidents.md`, `<branch>` = `p6.3-complaints-accidents`.


### Phase 7 — Production readiness

Goal: secure, fast, deployed, imported, trained. Ask DSCC for servers, hostnames, certificates, backup storage, SMTP, retention periods, legacy data **at the start**. **Exit (M2 pilot):** §13.5.

#### P7.1 — Security hardening ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P7.1-security-hardening.md` |
| Branch | `p7.1-security` |
| Model | Opus if available |
| Needs merged | Phase 6 |
| Extra line for KICKOFF | Endpoint coverage test must reach zero gaps. App DB role cannot UPDATE/DELETE append-only tables. |
| Watch for (say no) | Weakening CSP to make something work; allow-listing vulnerabilities without expiry. |
| You check | Read the ZAP and scanner reports; click through every major screen under the new CSP. |

```bash
# your verification after Claude's report
make ci && make e2e
docker compose exec backend python manage.py check --deploy --settings=config.settings.prod
docker compose exec backend python manage.py check_prod_safety
```

Kickoff shortcut: `<ID>` = `P7.1`, `<FILE>` = `P7.1-security-hardening.md`, `<branch>` = `p7.1-security`.

#### P7.2 — Performance & scalability

| | |
| --- | --- |
| Prompt | `docs/prompts/P7.2-performance.md` |
| Branch | `p7.2-performance` |
| Model | Sonnet (Opus for partitioning) |
| Needs merged | P7.1 |
| Extra line for KICKOFF | Perf work only on the separate perf database. Partition migration must be resumable. |
| Watch for (say no) | Running the perf generator against the dev DB; removing tests to speed CI. |
| You check | Read the baseline vs final table; confirm the reference VM matches what DSCC will provide. |

```bash
# your verification after Claude's report
make perf-data && make perf-up
k6 run perf/k6/officer_mix.js
make ci
```

Kickoff shortcut: `<ID>` = `P7.2`, `<FILE>` = `P7.2-performance.md`, `<branch>` = `p7.2-performance`.

#### P7.3 — Deployment & operations

| | |
| --- | --- |
| Prompt | `docs/prompts/P7.3-deployment-operations.md` |
| Branch | `p7.3-deploy-ops` |
| Model | Sonnet |
| Needs merged | P7.2 |
| Extra line for KICKOFF | Secrets as files; migrations expand/contract; backups encrypted and off-host; restore actually performed. |
| Watch for (say no) | Secrets in compose files or git; backups on the same host. |
| You check | Deploy to a staging VM yourself; receive a test alert email; roll back once. Keep the backup private key offline. |

```bash
# your verification after Claude's report
make ci
make deploy ENV=staging VERSION=<tag>
make restore-drill HOST=<scratch>
```

Kickoff shortcut: `<ID>` = `P7.3`, `<FILE>` = `P7.3-deployment-operations.md`, `<branch>` = `p7.3-deploy-ops`.

#### P7.4 — UAT, data migration, training & go-live

| | |
| --- | --- |
| Prompt | `docs/prompts/P7.4-uat-migration-training.md` |
| Branch | `p7.4-uat-golive` |
| Model | Sonnet |
| Needs merged | P7.3 |
| Extra line for KICKOFF | Imports use the app's validators/services; every imported record has provenance; rollback by batch. |
| Watch for (say no) | Import code bypassing business rules; plate serial conflicts ignored. |
| You check | Import the sample file, read the error report, roll back, re-import; read one Bangla manual end to end. |

```bash
# your verification after Claude's report
make migrate && make test && make ci
make import-dry-run TYPE=registrations FILE=docs/uat/import-templates/samples/registrations_sample.xlsx
```

Kickoff shortcut: `<ID>` = `P7.4`, `<FILE>` = `P7.4-uat-migration-training.md`, `<branch>` = `p7.4-uat-golive`.


### Phase 8 — AI assistant

Goal: Bangla/English assistant on a local Qwen model, measured on the 200-question set. **Exit (M3):** §14.5.

#### P8.1 — Assistant tools & query understanding

| | |
| --- | --- |
| Prompt | `docs/prompts/P8.1-assistant-tools.md` |
| Branch | `p8.1-ai-tools` |
| Model | Sonnet |
| Needs merged | Phase 7 (at least P5.1, P6.3) |
| Extra line for KICKOFF | Read-only tools only; tools must cover every expected tool/param in `docs/ai/eval/questions_v1.yaml`. Tune with the dev split only. |
| Watch for (say no) | Tools returning NID/mobile/address; new SQL inside tools instead of selectors. |
| You check | Read the router baseline per language; check sample Bangla template answers. |

```bash
# your verification after Claude's report
make test && make ci
docker compose exec backend python manage.py assistant_router_baseline --split dev
```

Kickoff shortcut: `<ID>` = `P8.1`, `<FILE>` = `P8.1-assistant-tools.md`, `<branch>` = `p8.1-ai-tools`.

#### P8.2 — Local LLM runtime & Ask panel

| | |
| --- | --- |
| Prompt | `docs/prompts/P8.2-local-llm-ask-panel.md` |
| Branch | `p8.2-ai-runtime` |
| Model | Sonnet (Opus for orchestrator) |
| Needs merged | P8.1 |
| Extra line for KICKOFF | Start with a small Qwen 2.5 via Ollama (verify exact tag). Default answer mode hybrid; every number must come from tool results. |
| Watch for (say no) | Calling external AI APIs; few-shot examples taken from the test split. |
| You check | Ask 10 questions in Bangla and 10 in English; try the PII and delete refusals. |

```bash
# your verification after Claude's report
make ai-up && make ai-pull MODEL=qwen2.5:3b
make test && make ci
```

Kickoff shortcut: `<ID>` = `P8.2`, `<FILE>` = `P8.2-local-llm-ask-panel.md`, `<branch>` = `p8.2-ai-runtime`.

#### P8.3 — Evaluation & model choice

| | |
| --- | --- |
| Prompt | `docs/prompts/P8.3-evaluation-model-choice.md` |
| Branch | `p8.3-ai-eval` |
| Model | Sonnet |
| Needs merged | P8.2 |
| Extra line for KICKOFF | Run all 400 prompts; test split max 3 runs; if Qwen 2.5 misses targets, try `qwen3.5:9b` (verify tag). Record decision in ADR-025. |
| Watch for (say no) | Tuning on test questions; editing questions_v1 after the first test run. |
| You check | Read the comparison table; score 40 Bangla answers in the human review sheet; agree the model decision. |

```bash
# your verification after Claude's report
make eval-db
docker compose exec backend python manage.py ai_eval --model qwen2.5:3b --mode hybrid --lang both --split dev
make ci
```

Kickoff shortcut: `<ID>` = `P8.3`, `<FILE>` = `P8.3-evaluation-model-choice.md`, `<branch>` = `p8.3-ai-eval`.


### Phase 9 — Integrations (GPS optional; no EC/BRTA)

Goal: NID ownership summary + DNCC data sharing (no EC/BRTA); GPS only if adopted. **Order:** P9.3 any time after Phase 7; P9.1 → P9.2 only with GPS. **Exit (M4):** §15.4.

#### P9.3 — NID ownership & DNCC sharing ★ review mandatory

| | |
| --- | --- |
| Prompt | `docs/prompts/P9.3-nid-ownership-dncc-sharing.md` |
| Branch | `p9.3-nid-ownership-intercc` |
| Model | Sonnet (Opus for signing) |
| Needs merged | Phase 7 |
| Extra line for KICKOFF | One ownership-count service used everywhere. No EC or BRTA calls. Exchange shares only hash + count, signed; sharing off by default. |
| Watch for (say no) | Duplicate counting code left in old places; raw NIDs in export files. |
| You check | Check the Owner profile card for 4 kinds of owner; run the counter check; open an export file. |

```bash
# your verification after Claude's report
make migrate && make test && make ci
docker compose exec backend python manage.py intercc_export --dry-run
```

Kickoff shortcut: `<ID>` = `P9.3`, `<FILE>` = `P9.3-nid-ownership-dncc-sharing.md`, `<branch>` = `p9.3-nid-ownership-intercc`.

#### P9.1 — GPS devices & ingestion (only if GPS adopted)

| | |
| --- | --- |
| Prompt | `docs/prompts/P9.1-gps-devices-ingestion.md` |
| Branch | `p9.1-gps-ingestion` |
| Model | Sonnet |
| Needs merged | Phase 7 |
| Extra line for KICKOFF | Everything behind `GPS_ENABLED` (default false). Traccar config only from its official docs. |
| Watch for (say no) | GPS features visible with the flag off; track history without permission/audit. |
| You check | Watch 'Tracked now'; switch the flag off and confirm everything disappears. |

```bash
# your verification after Claude's report
make test && make ci
GPS_ENABLED=true make up
docker compose exec backend python manage.py gps_simulate --devices 200 --minutes 10 --speed fast
```

Kickoff shortcut: `<ID>` = `P9.1`, `<FILE>` = `P9.1-gps-devices-ingestion.md`, `<branch>` = `p9.1-gps-ingestion`.

#### P9.2 — Geofencing, live map & replay (only if GPS adopted)

| | |
| --- | --- |
| Prompt | `docs/prompts/P9.2-geofencing-live-map.md` |
| Branch | `p9.2-gps-geofence` |
| Model | Opus if available |
| Needs merged | P9.1 |
| Extra line for KICKOFF | Debounced events; GPS creates reviewable drafts only — never automatic penalties. |
| Watch for (say no) | Alert flapping on GPS noise; auto-confirmed violations. |
| You check | Run the leave-zone and school-area scenarios; turn one event into a violation draft; replay a track. |

```bash
# your verification after Claude's report
make test && make ci
docker compose exec backend python manage.py gps_simulate --scenario leave_zone --devices 5 --speed fast
```

Kickoff shortcut: `<ID>` = `P9.2`, `<FILE>` = `P9.2-geofencing-live-map.md`, `<branch>` = `p9.2-gps-geofence`.


---

## Part D — Parallel work with two Claude Code sessions (optional)

Safe pairs: P0.2 ‖ P0.3 · P2.3 ‖ P2.4 · P3.6 ‖ P3.3 · P5.2 ‖ P5.3 ‖ P5.4 · P9.3 ‖ Phase 8.

```bash
git worktree add ../dscc-a -b <branch-a> main
git worktree add ../dscc-b -b <branch-b> main
# terminal 1: cd ../dscc-a && claude     terminal 2: cd ../dscc-b && claude
```
Only one worktree runs the Docker stack at a time (ports). Merge one branch, then in the other session:
```
Rebase this branch on main, resolve conflicts keeping both sides' changes
(Makefile targets, compose services, nginx routes, migrations order), re-run
section 8 of the prompt and paste outputs.
```
Never let two sessions create migrations for the **same app** at the same time.

---

## Part E — What to bring back to the chat with me

After each phase (or whenever something deviates), paste the sub-phase reports or a short summary of: deviations from the prompt, new decisions/ADRs, items still pending from DSCC, and anything the next prompts must account for. I'll adjust the later prompts before you run them.

---

## Part F — Weekly rhythm (suggested)

| When | Do |
| --- | --- |
| Start of day | `git pull`; read `TODO.md`; pick the next sub-phase; create branch |
| During | Standard loop (Part B); one sub-phase per session |
| End of day | Commit; push branch; note blockers in `TODO.md` Follow-ups |
| End of phase | Exit check in `HOW_TO_USE.md`; tag the release (`git tag v0.<phase>.0 && git push --tags`); send me the reports |
| Before DSCC meetings | `make demo-reset`, rehearse `docs/demo/DEMO_SCRIPT.md` |
