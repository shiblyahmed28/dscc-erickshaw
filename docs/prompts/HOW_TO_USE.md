# How to run the prompts with an AI coding agent

Each prompt in this folder is a **work order for one sub-phase**. You don't paste the whole project into the chat; the agent reads the repository files itself. Your job is to start each session the same way, approve the plan, check the result, and merge.

## 1. One-time setup

1. **Get the tools:** Git, Docker Desktop (or Docker Engine + Compose v2), Node 22 LTS, Python 3.12, `pre-commit` (`pip install pre-commit`), and your agent (Claude Code, or a free-model tool — §5).
2. **Create the repo:**
   ```bash
   unzip dscc-erickshaw-docs.zip        # creates ./dscc-erickshaw with all docs
   cd dscc-erickshaw
   git init -b main && git add . && git commit -m "docs: initial documentation pack"
   ```
   (Optional) create an empty private repo on GitHub and `git remote add origin …; git push -u origin main`.
3. **Prepare Gmail for email OTP and notifications** (needed from P0.1's Gmail check, required from P0.4):
   1. Use a dedicated project Gmail (or Google Workspace) account — not your personal one.
   2. Google Account → Security → turn on **2-Step Verification**.
   3. Google Account → Security → **App passwords** → create one named `DSCC E-Rickshaw` → copy the 16-character code.
   4. After P0.1 creates `.env`, set `EMAIL_MODE=gmail`, `EMAIL_HOST_USER=<that gmail>`, `EMAIL_HOST_PASSWORD=<app password>`, `DEFAULT_FROM_EMAIL="DSCC E-Rickshaw <that gmail>"`. Keep `EMAIL_MODE=mailpit` for everyday development so test mails don't hit real inboxes.
   - If "App passwords" is missing, 2-Step Verification is off, or a Workspace admin has disabled it.
   - Free Gmail sends to a limited number of recipients per day — fine for the demo, not for go-live.

## 2. The loop for every sub-phase

```
① new session → ② kickoff message → ③ review the plan → ④ let it build → ⑤ read the report
→ ⑥ verify yourself → ⑦ (optional) review session → ⑧ merge → ⑨ ask Claude (chat) for the next prompt
```

1. **Start a fresh session** for each sub-phase (Claude Code: `/clear`, or quit and run `claude` again). Old context makes agents sloppy.
2. **Put the prompt file in the repo** at `docs/prompts/P<n.m>-<slug>.md` and commit it on `main` first, so the agent reads it from disk.
3. **Send the kickoff message** (§3). Use plan mode for the first message.
4. **Review the plan.** Check that it touches only what the prompt's scope allows. If it plans extras, say "remove X, it's out of scope". Approve.
5. **Let it build.** Answer its questions. Don't accept "I'll skip the tests for now".
6. **Read the report.** It must list commands run and their results. "Should work" isn't a result.
7. **Verify yourself:** run the commands in the prompt's "Done when" and "Verify" sections. Look at the app in the browser where relevant.
8. **Merge:** `git checkout main && git merge --no-ff p0.1-repo-docker && git push`.
9. Come back to the chat and ask for the next prompt (paste the agent's report if anything deviated — the next prompt will account for it).

## 3. Kickoff messages (copy-paste)

### Claude Code (Sonnet)

Claude Code reads `CLAUDE.md` automatically, which imports `AGENTS.md`.

```
We are starting sub-phase P0.1 of the DSCC E-Rickshaw project.

1. Read CLAUDE.md, AGENTS.md, TODO.md, and docs/prompts/P0.1-repo-docker.md in full,
   plus every file listed in its "Read first" section.
2. Then give me your plan: the files you will create or change, in order,
   and anything in the prompt that is unclear or conflicts with the docs.
3. Do not write any files until I approve the plan.

Follow the prompt exactly. Stay inside its scope. When finished, run every command
in its "Verify" section, paste the real outputs, update the docs it lists,
and give me the report in the CLAUDE.md format.
```

Tips for Claude Code:
- Press **Shift+Tab** to switch to plan mode before sending, so it cannot edit files until you approve.
- When it asks for permission to run commands, allow `docker compose`, `make`, `git`, `npm`, `pip`, `pytest`; refuse anything that deletes volumes or rewrites git history.
- Model choice: **Sonnet** for most sub-phases. If you have Opus access, use it for the hardest ones: P1.2 (RBAC), P3.2 (approval engine), P3.4 (issuance), P3.5 (limits/concurrency), P4.2 (payments).
- If the session gets long (many errors), let it finish the current step, commit, then `/clear` and send: `Continue P0.1 from where the last session stopped. Read TODO.md, git log, and the prompt, then tell me what remains.`

### Free / other models (Kilo Code, Cline, Roo, OpenCode, Aider, Codex CLI, Gemini CLI, with Qwen-Coder, DeepSeek, GLM, etc.)

Many of these tools read `AGENTS.md` automatically; some don't. Be explicit and give smaller steps, because these models lose track of long instructions more easily.

```
You are working in the repository dscc-erickshaw.
Read these files fully before doing anything: AGENTS.md, TODO.md,
docs/prompts/P0.1-repo-docker.md, and the files in its "Read first" section.
AGENTS.md rules are mandatory.

Work ONLY on sections 5.1 to 5.4 of the prompt in this step.
First list the files you will create. Wait for my "go".
After building, run the commands I name, show their real output, and stop.
```

Then continue with: `Now do sections 5.5 to 5.7.` → `Now 5.8 and 5.9, then run section 7 and show outputs.` → `Now update the docs in section 8 and commit as in section 9.`

Tips for free models:
- If the tool supports "attach files" or `@file`, attach `AGENTS.md` and the prompt explicitly.
- Keep each step to roughly a third of a prompt; check the result before the next step.
- Ask it to show the full content of any file it claims to have created if you suspect it didn't.
- Watch for invented versions or image tags — ask it to verify each tag exists.
- Never let it "fix" a failing test by deleting or weakening it (AGENTS.md hard rule 14).

## 4. Review session (recommended for P1–P4)

Open a fresh session (a different model is even better) on the feature branch:

```
Review branch p0.1-repo-docker against main.
Read AGENTS.md (§4 Definition of done, §5 Hard rules), docs/TESTING.md §6,
and docs/prompts/P0.1-repo-docker.md.
Do not change code. List: (1) scope violations, (2) hard-rule violations,
(3) missing tests or docs, (4) anything that will break later phases.
Rank by severity, cite files and lines.
```

Then hand the findings to the builder session: `Fix findings 1–4 from this review: …`

## 5. When things go wrong

| Symptom | What to do |
| --- | --- |
| Agent wants to do work from a later sub-phase | "Out of scope for P0.1. Add it to TODO.md Follow-ups instead." |
| Docker service unhealthy | Ask it to run `make logs s=<service>` and fix the cause, not to remove the health check |
| Port already in use | Change the host port in `.env`/compose and the README ports table together |
| Agent says done but didn't run checks | "Run section 7 now and paste the real output." |
| Same error 3 times | Stop. `/clear`, then: "Read the error below and the relevant files. Explain the cause before changing anything." |
| Needs a decision not in the docs | Answer it, then ask it to record the answer in `docs/DECISIONS.md` |
| Gmail rejects login (535) | App password missing or wrong; 2-Step Verification off; `EMAIL_HOST_USER` must be the full Gmail address |

## 6. Phase 0 runbook

### 6.1 Order and timing

```
P0.1 ──► P0.2 ─┐
     └─► P0.3 ─┴─► P0.4 ──► P0.5 ──► Phase 0 review ──► Phase 1 prompts
```

| Prompt | Branch | Suggested model | Human checkpoint before merging |
| --- | --- | --- | --- |
| P0.1 Repo & Docker | `p0.1-repo-docker` | Sonnet / any | `make smoke` green; Keycloak console opens; `make mail-test` (Mailpit), then once with Gmail |
| P0.2 Backend skeleton | `p0.2-backend-skeleton` | Sonnet | `/api/v1/health/` all ok; `/admin/` login; `make test-be` |
| P0.3 Frontend shell | `p0.3-frontend-shell` | Sonnet | Compare `/officer/` with the mockup in all 3 themes and both languages, at desktop and phone width |
| P0.4 Keycloak & auth | `p0.4-keycloak-auth` | **Opus if available**, else Sonnet (most complex in Phase 0) | Enrol TOTP with an authenticator app; citizen register + email code (Mailpit and Gmail); logout; lockout |
| P0.5 CI | `p0.5-ci` | Sonnet / any | Push to GitHub, open PR, all checks green; run the e2e workflow once |

### 6.2 Running P0.2 and P0.3 in parallel (optional)

Two sessions at once save time. Use **git worktrees** so they don't trample each other:

```bash
# after P0.1 is merged into main
git worktree add ../dscc-be -b p0.2-backend-skeleton main
git worktree add ../dscc-fe -b p0.3-frontend-shell  main
# terminal 1: cd ../dscc-be && claude      → kickoff for P0.2
# terminal 2: cd ../dscc-fe && claude      → kickoff for P0.3
```

Only one stack can use ports 8080/8081/… at a time: let the backend session own `make up`; tell the frontend session to run `npm run dev` and tests inside its container only when the other stack is down, or run them one after another. Merge P0.2 first, then rebase P0.3 on `main` (expect small conflicts in `Makefile`, `.env.example`, `nginx.conf`, `docker-compose.yml`; ask the P0.3 session to resolve them: "Rebase on main and resolve conflicts, keeping both sides' targets/routes; final `COMPOSE_PROFILES=backend,frontend`."). If this feels like too much, just run P0.2 then P0.3.

### 6.3 Kickoff message for any Phase 0 prompt (Claude Code)

Replace `<ID>` and `<FILE>`:

```
We are starting sub-phase <ID> of the DSCC E-Rickshaw project.

1. Read CLAUDE.md, AGENTS.md, TODO.md, and docs/prompts/<FILE> in full,
   plus every file listed in its "Read first" section.
2. Check that its dependencies are merged (git log main) and tell me if not.
3. Give me your plan: files you will create or change, in order, and anything
   unclear or conflicting with the docs. Do not write files until I approve.

Follow the prompt exactly and stay inside its scope. When finished, run every
command in its "Verify" section, paste the real outputs, update the docs it lists,
commit as in its "Commit plan", and give me the report in the CLAUDE.md format.
```

| `<ID>` | `<FILE>` |
| --- | --- |
| P0.1 | `P0.1-repo-docker.md` |
| P0.2 | `P0.2-backend-skeleton.md` |
| P0.3 | `P0.3-frontend-shell.md` |
| P0.4 | `P0.4-keycloak-auth.md` |
| P0.5 | `P0.5-ci-quality-gates.md` |

### 6.4 Splitting each prompt for free models

Send the kickoff for free models (§3), then one chunk at a time. Check each chunk's output before sending the next.

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 |
| --- | --- | --- | --- | --- |
| P0.1 | §5.1–5.4 | §5.5–5.7 | §5.8–5.9 + §7 | §8–9 |
| P0.2 | §5.1–5.2 | §5.3–5.4 + migrate | §5.5 + tests for it | §5.6–5.8, §8–10 |
| P0.3 | §5.1–5.2 | §5.3 + its tests | §5.4–5.6 | §5.7–5.8, §8–10 |
| P0.4 | §5.1 (Keycloak only; prove realm imports) | §5.2 backend + tests | §5.3 frontend | §5.4–5.5, §8–10 |
| P0.5 | §5 steps 1–2 | steps 3–4 | steps 5–9 | §8–10 |

### 6.5 Things only you can do in Phase 0

- Create the Gmail app password and put it in `.env` (never paste it into the chat with the agent if you can avoid it — edit `.env` yourself).
- Scan the TOTP QR code with your phone (P0.4).
- Create the GitHub repository, push, and set branch protection (P0.5).
- Decide if anything the agent flags as "needs decision" goes into `docs/DECISIONS.md`.

### 6.6 Phase 0 exit check (milestone M0)

Before asking for the Phase 1 prompts, confirm:

- [ ] `make nuke && make up && make migrate && make seed-dev-users && make smoke` works from scratch
- [ ] Staff login with TOTP and citizen login with email code both work; logout works
- [ ] Officer Portal shell matches the mockup in 3 themes × 2 languages
- [ ] `make ci` green locally; GitHub checks green on `main`
- [ ] `TODO.md` shows P0.1–P0.5 ticked; `CHANGELOG.md` has 5 entries; ADR-001 has real versions

Then send the agent reports (or a summary of deviations) back in this chat and ask for the Phase 1 prompts.

## 7. Phase 1 runbook

### 7.1 Order

```
P1.1 ──► P1.2 ──► P1.3 ──► P1.4 ──► Phase 1 review ──► Phase 2
                  (P1.4 may start after P1.2 if you want two sessions; it only needs P1.1 + P1.2)
```

| Prompt | Branch | Suggested model | Review session | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P1.1 Core framework | `p1.1-core-framework` | Sonnet | yes | `make seed` twice (no changes 2nd time); upload a PDF on `/officer/dev/upload`, open the link, see it in the Audit log; **check the holiday list** the agent loaded against the official 2026 government holiday notice and add the missing dates |
| P1.2 Identity & access | `p1.2-identity-access` | **Opus if available** | **mandatory** | Create a custom role + user in the UI; log in as that user in a private window; confirm restricted menu, 403 page, disable/enable |
| P1.3 Geo masters | `p1.3-geo-masters` | Sonnet | yes | Zones page colour change (contrast check), move 3 wards between zones, see map update; remember everything is SAMPLE until DSCC provides official wards/colours |
| P1.4 Rules, fees & calendar | `p1.4-rules-fees-calendar` | Sonnet | yes | Change a fee from next month and check today's quote is unchanged; flip NID limit WARN↔BLOCK; mark a holiday |

Use the same kickoff message as §6.3 with these values:

| `<ID>` | `<FILE>` |
| --- | --- |
| P1.1 | `P1.1-core-framework.md` |
| P1.2 | `P1.2-identity-access.md` |
| P1.3 | `P1.3-geo-masters.md` |
| P1.4 | `P1.4-rules-fees-calendar.md` |

### 7.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P1.1 | §5 steps 1–3 + tests | step 4 (rules) + tests | steps 5–6 (calendar, numbering) + tests | steps 7–9 (files, audit, seed_all) + tests | step 10 (frontend) + §8–10 |
| P1.2 | §5.1–5.2 + tests | §5.3 (access, HasPermission, scoping) + tests | §5.4 (services, API) + tests | §5.5 frontend | §5.6–5.7, §8–10 |
| P1.3 | §5.1–5.2 + tests | §5.3–5.4 + tests | §5.5 frontend | §5.6, §8–10 | — |
| P1.4 | §5.1 + tests | §5.2–5.3 + tests | §5.4 frontend | §8–10 | — |

Always end each chunk with: `Run make test-be (or test-fe) and paste the real output. Stop.`

### 7.3 Review prompt (use after each Phase 1 sub-phase)

```
Review branch <branch> against main. Read AGENTS.md §4–5, docs/TESTING.md §6,
and docs/prompts/<FILE>. Do not change code.
Report, ranked by severity with file:line:
1) scope violations, 2) hard-rule violations (regulated values in code, missing
zone scope, missing audit, missing transaction/lock, PII leaks),
3) missing or weak tests (tests that would pass without the feature),
4) bn/en string gaps, 5) anything that will hurt Phase 2 (person/vehicle registry).
```

For P1.2 add: `6) every viewset has a permission_map entry for every action; any unmapped action is a critical finding.`

### 7.4 Things only you can do in Phase 1

- Verify the 2026 holiday list (P1.1) — lunar holidays especially.
- Decide whether to keep the sample zone names/colours for the demo or get DSCC's choice (P1.3).
- Set real role/permission combinations with DSCC later; the defaults are a starting point (P1.2).

### 7.5 Phase 1 exit check

- [ ] `make nuke && make up && make migrate && make seed && make seed-dev-users && make smoke && make ci` all green
- [ ] Custom role + user created from UI; scoped officer sees only their zone's data in scoped lists
- [ ] 4 zones with colours on the map; wards movable; restricted road visible
- [ ] Fees match Schedule II; NID limit mode switch works; holiday changes deadlines
- [ ] Audit log shows every change above
- [ ] TODO.md P1.1–P1.4 ticked; ADR-014 to ADR-017 written

Then ask for the Phase 2 prompts (mention any deviations from the agents' reports).

## 8. Phase 2 runbook

### 8.1 Order

```
P2.1 ──► P2.2 ──┬─► P2.3 ──┐
                └─► P2.4 ──┴─► Phase 2 review ──► Phase 3
```

P2.3 and P2.4 can run in parallel after P2.2 (two worktrees, as in §6.2). Merge P2.3 first: P2.4's profile shows the application created by the wizard.

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P2.1 Person registry | `p2.1-person-registry` | **Opus if available** (encryption) | **mandatory** | Create a person with a Bangla-digit NID; check in `make psql` that only ciphertext/hash/last 4 are stored; try the same NID again (409); reveal with reason and see it in the Audit log |
| P2.2 Vehicles & garages | `p2.2-vehicles-garages` | Sonnet | yes | Duplicate chassis warning; DAY+NIGHT drivers ok, second DAY refused; garage placed on the map gets the right ward |
| P2.3 Assisted entry wizard | `p2.3-assisted-entry` | Sonnet (Opus for the submit transaction if available) | yes | Walk the whole wizard as `operator@dscc.local`; leave half-way and resume; check the SLA date skips Fri/Sat and holidays |
| P2.4 Profiles | `p2.4-profiles` | Sonnet | yes | Open the three profiles for the wizard's application; print one; open the driver card PDF and check the Bangla text carefully |

Kickoff message: same as §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P2.1 | `P2.1-person-registry.md` |
| P2.2 | `P2.2-vehicles-garages.md` |
| P2.3 | `P2.3-assisted-entry-wizard.md` |
| P2.4 | `P2.4-profiles-360.md` |

### 8.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P2.1 | §5.1 (pii) + its tests | §5.2–5.3 + tests | §5.4–5.5 + API tests | §5.6 frontend | security log test, §8–10 |
| P2.2 | §5.1 models + constraint tests | §5.2–5.3 + tests | §5.4 API + tests | §5.5 frontend | §8–10 |
| P2.3 | §5.1–5.2 (models, services) + tests | §5.3 API + tests | §5.4 wizard steps 1–3 | wizard steps 4–6 + detail page | e2e E3, §8–10 |
| P2.4 | steps 1–3 (selectors, contracts, endpoints) + tests | step 4 (PDF) + tests | step 5 profiles | step 5 search, timeline, print | §8–10 |

### 8.3 Extra review points for Phase 2

Add to the §7.3 review prompt:

```
6) Search the diff and test logs for any full NID (10/13/17 digits) in logs,
   audit JSON, URLs, cache keys, exceptions or fixtures — critical if found.
7) Every new DB constraint from DATABASE.md exists in a migration and has a test.
8) Profile payload field names match the frozen contract in P2.4 §4.
```

### 8.4 Things only you can do in Phase 2

- Keep the real `PII_ENCRYPTION_KEY` and `PII_HASH_PEPPER` safe. Changing the pepper later breaks NID search, so decide them before any real data is entered.
- Never type a real person's NID into dev or demo; use `999…` numbers.
- Check the Bangla rendering of the driver card PDF; tell the agent exactly which glyphs look wrong if any.

### 8.5 Phase 2 exit check

- [ ] Counter wizard → SUBMITTED application with owner, vehicle, garage, 2 drivers, documents
- [ ] Owner profile shows all vehicles + 5-limit meter; driver profile shows card + vehicles; vehicle profile shows everything with P3/P4 placeholders
- [ ] No plain NID anywhere except the reveal response (security test green)
- [ ] Scoped officer sees only their zone's vehicles/applications
- [ ] `make ci` green; TODO.md P2.1–P2.4 ticked

Then ask for the Phase 3 prompts.

## 9. Phase 3 runbook

### 9.1 Order

```
P3.1 ──► P3.2 ──► P3.3 ──► P3.4 ──► P3.5 ──► Phase 3 review ──► Phase 4
           └──► P3.6 (may start right after P3.2 in a second session; it only needs the event catalogue)
```

Phase 3 is the heart of the system. Go slower here: one sub-phase per day is fine.

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P3.1 Citizen apply & track | `p3.1-citizen-apply` | Sonnet | yes | Do the whole citizen journey on your phone (LAN IP); try linking someone else's NID → neutral refusal |
| P3.2 Approval engine | `p3.2-approval-engine` | **Opus if available** | **mandatory** | Run one application through all 4 steps with the dev users; return → resubmit; clarification; escalate; watch SLA chips |
| P3.3 Fitness | `p3.3-fitness` | Sonnet | yes | Pass and fail inspections; countersign from the Traffic task; open both PDFs |
| P3.4 Issuance | `p3.4-issuance` | **Opus if available** | **mandatory** | View the plate PDF, scan the QR with your phone, tamper the URL and see `signature_valid=false`; check Blue Book content |
| P3.5 Limits & appeals | `p3.5-limits-appeals` | **Opus if available** | **mandatory** | 6th vehicle WARN then BLOCK; reject → letter → appeal → overturn; transfer and cancel |
| P3.6 Notifications | `p3.6-notifications` | Sonnet | yes | Watch Mailpit during a full run; once with `EMAIL_MODE=gmail` to your inbox; check Bangla and English emails |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P3.1 | `P3.1-citizen-apply-track.md` |
| P3.2 | `P3.2-approval-engine.md` |
| P3.3 | `P3.3-fitness-inspection.md` |
| P3.4 | `P3.4-registration-issuance.md` |
| P3.5 | `P3.5-limits-rejection-appeals.md` |
| P3.6 | `P3.6-notifications.md` |

### 9.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P3.1 | steps 1–3 + tests | step 4 API + object-level tests | step 5 frontend (home, profile) | step 5 wizard + tracking | e2e E4, §8–10 |
| P3.2 | step 1 events + tests | steps 2–3 models + engine + tests | steps 4–5 gates, SLA, resubmission + tests | step 6 API + tests | step 7 frontend, §8–10 |
| P3.3 | steps 1–2 + tests | steps 3–4 gates, PDFs + tests | step 5 API | step 6 frontend | §8–10 |
| P3.4 | steps 1–2 models, plates, QR, eligibility + tests | steps 3–4 issuance + cycle + tests | step 5 PDFs | steps 6–7 API + frontend | §8–10 |
| P3.5 | step 1 limits + concurrency tests | steps 2–3 nightly job, rejection letters | step 4 appeals | step 5 other application types | e2e E6, §8–10 |
| P3.6 | steps 1–3 + tests | step 4 API + tests | step 5 frontend | §8–10 | — |

Free models struggle most with P3.2, P3.4 and P3.5 (transactions, locks, concurrency). If you only have free models, ask for a **plan first, code second**, and run the concurrency tests yourself (`make test-be` with `-k concurrency`).

### 9.3 Extra review points for Phase 3

Add to the §7.3 review prompt:

```
6) Every limit/quota/serial/number check that can race uses transaction.atomic()
   + select_for_update() on the right rows, and has a thread-based test.
7) Every state change emits its event from the catalogue (ARCHITECTURE §5b) via
   core.events (on_commit), and writes audit.
8) No PII (NID, mobile) in events, notifications, public verify responses or QR.
9) Gates and permissions cannot be bypassed by calling the API directly.
```

### 9.4 Things only you can do in Phase 3

- Confirm the plate size with DSCC (`PLATE_SIZE_MM`; 300×150 mm is a placeholder).
- Generate the QR signing key once and keep it — changing it invalidates every printed QR signature.
- Check the Bangla wording of the rejection letter, appeal letter and email templates; edit templates in Settings if needed.
- Decide WARN or BLOCK for the 5-vehicle rule for the demo.

### 9.5 Phase 3 exit check (core of milestone M1)

- [ ] Citizen (phone) and counter applications both go Reviewer → Inspector → Traffic → Approver → plate/QR/Blue Book issued
- [ ] QR scan shows VALID; tampered link shows invalid signature; cancelled vehicle shows CANCELLED
- [ ] 6th vehicle: WARN flags, BLOCK refuses; quota refuses when full
- [ ] Reject → letter → appeal → overturn/uphold works; transfer and cancel work
- [ ] Emails arrive in bn/en (Mailpit; once via Gmail); bell shows officer notifications
- [ ] `make ci` green; e2e E1–E6 green; TODO.md P3.1–P3.6 ticked

Then ask for the Phase 4 prompts.

## 10. Phase 4 runbook

### 10.1 Order

```
P4.1 ──► P4.2 ──► P4.3 ──► Phase 4 review ──► Phase 5
```

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P4.1 Invoices & cycles | `p4.1-invoices-cycles` | Sonnet (Opus for the cycle/status logic if available) | yes | Check one invoice PDF (Bangla amount in words); run `make simulate-days DAYS=320` and watch a vehicle become not eligible, then eligible after paying |
| P4.2 Payments | `p4.2-payments` | **Opus if available** | **mandatory** | Pay via each mock channel; try Success/Fail/Cancel/Delay; counter cash + bank slip; reverse one payment |
| P4.3 Finance ops | `p4.3-finance-ops` | Sonnet | yes | Reconcile a mock statement; resolve the 2 mismatches; refund with two different users; close a counter day |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P4.1 | `P4.1-invoices-annual-cycles.md` |
| P4.2 | `P4.2-payment-channels.md` |
| P4.3 | `P4.3-finance-operations.md` |

### 10.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P4.1 | steps 1–2 (+ amount in words tests) | step 3 wiring + gate tests | step 4 cycles + jobs + time-travel tests | steps 5–6 selectors, API | steps 7–9 frontend, templates, §8–10 |
| P4.2 | steps 1–2 models + mock gateway + tests | step 3 services, idempotency, poller + concurrency tests | steps 4–5 replace mock-pay, receipts | step 6 API + tests | steps 7–9 frontend, docs, e2e E7 |
| P4.3 | steps 1–2 reconciliation + tests | refunds + counter day + tests | step 3 API | step 4 frontend | steps 5–7, §8–10 |

### 10.3 Extra review points for Phase 4

Add to the §7.3 review prompt:

```
6) Money is Decimal everywhere (models, services, serializers, tests); no float.
7) An invoice is marked paid only after query() confirms status, amount, currency
   and reference; duplicate/concurrent callbacks cannot double-apply.
8) No merchant secret or token in logs, raw payload fields, API responses or fixtures.
9) Real gateway adapters contain no guessed endpoints/fields; anything unverified
   is marked TODO(PAYMENT-DOCS) and disabled by default.
10) Revenue totals = SUCCESS minus REVERSED; refunds reported separately; fiscal year Jul–Jun.
```

### 10.4 Things only you can do in Phase 4

- Get sandbox/merchant credentials and the official integration documents for bKash, Nagad and SSLCommerz from DSCC/the providers; find out how DSCC wants Rocket handled. Put credentials only in `.env`, then ask the agent (small follow-up task) to finish and test that adapter against the real docs.
- Ask DSCC for sample settlement statements per channel to tune the reconciliation presets.
- Get DSCC's refund policy (window, which fees are refundable) and the late-renewal fee, if any.

### 10.5 Phase 4 exit check

- [ ] Citizen pays FORM + registration fee online (mock) before submission; fitness fee paid before inspection completes
- [ ] Renewal cycles, reminders and OVERDUE work under `simulate-days`; eligibility follows
- [ ] All mock channels + counter cash + bank slip work; receipts emailed; reversal works
- [ ] Reconciliation, refunds (two people), counter closing, collections export work
- [ ] `make ci` green; e2e E1–E7 green; TODO.md P4.1–P4.3 ticked

Then ask for the Phase 5 prompts (status/KPI layer, dashboard, map, reports, demo data → milestone M1).

## 11. Phase 5 runbook

### 11.1 Order

```
P5.1 ──┬─► P5.2 ──┐
       ├─► P5.3 ──┼─► (P6.1) ──► P5.5 ──► Milestone M1 demo
       └─► P5.4 ──┘
```

- P5.2, P5.3 and P5.4 only need P5.1, so up to three sessions can run in parallel (worktrees, §6.2). If you work alone, do P5.2 → P5.3 → P5.4.
- Run **P6.1 (QR scan & verify, next phase's first prompt) before P5.5**, so the demo includes the field-scan scenes. If P6.1 isn't ready, run P5.5 anyway and re-run its script later.

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P5.1 KPI layer | `p5.1-kpi-layer` | **Opus if available** (SQL view parity) | **mandatory** | Read the Q1–Q13 JSON for "today" and "Zone গ / month"; check numbers make sense; benchmark timings |
| P5.2 Dashboard | `p5.2-dashboard` | Sonnet | yes | Compare with `docs/design/dscc-dashboard.html` in 3 themes × 2 languages; click every tile |
| P5.3 Map | `p5.3-map` | Sonnet | yes | Toggle every layer; click a zone and a garage; search a plate; try on your phone |
| P5.4 Reports | `p5.4-reports` | Sonnet | yes | Export one report in PDF, Excel and CSV and open each; check Bangla in all three |
| P5.5 Demo | `p5.5-demo` | Sonnet | yes | `make demo-reset`, then rehearse the full demo script yourself, timing it |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P5.1 | `P5.1-status-kpi-layer.md` |
| P5.2 | `P5.2-admin-dashboard.md` |
| P5.3 | `P5.3-map-view.md` |
| P5.4 | `P5.4-reports.md` |
| P5.5 | `P5.5-demo-data.md` |

### 11.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P5.1 | step 1 scans + tests | step 2 views + parity test | step 3 selectors + Q1–Q13 tests | steps 4–5 API, caching, refresh | step 6 benchmark, §8–10 |
| P5.2 | step 1 backend + tests | step 2 shared UI pieces | step 3 dashboard page | step 3 zone dashboard + list pages, step 4 | steps 5–6, e2e |
| P5.3 | step 1 endpoints + tests | step 2 map page + zone/ward layers | garages, points, roads layers | heat, scans, search, legend | steps 3–5, e2e |
| P5.4 | steps 1–2 + tests | step 3 renderers + tests | step 4 jobs, schedules + tests | step 5 API | steps 6–7 |
| P5.5 | step 1 generators + tests | step 2 seed_demo stages 1–4 | seed_demo stages 5–9 | steps 3–5 demo mode, presenters, checks | steps 6–9 script, screenshots |

### 11.3 Extra review points for Phase 5

```
6) Every number on dashboard/map/reports comes from reports/selectors (P5.1); no
   page computes its own version of a KPI.
7) The SQL view and fleet/eligibility.py agree (parity test exists and covers every condition).
8) "Operating now" is always labelled as observed (with its time window); never shown as a bare total.
9) Exports and drill-downs respect scope and permissions; downloads are audited.
10) Demo data: only 999-prefix NIDs; demo exemptions only active in DEMO_MODE.
```

### 11.4 Things only you can do in Phase 5

- Decide what the demo should emphasise for DSCC (revenue? zone control? enforcement?) and reorder scenes in `docs/demo/DEMO_SCRIPT.md`.
- Rehearse the script at least twice on the machine you'll present from; test phone access over the venue Wi-Fi or a hotspot.
- Prepare a fallback: screenshots in `docs/demo/screenshots/` in case the network fails.
- Replace SAMPLE zone names/colours with DSCC's choices if they give them before the demo (Settings → Zones & wards).

### 11.5 Phase 5 exit check (milestone M1)

- [ ] `make demo-reset` + `make demo-check` green; dashboard, map, reports populated
- [ ] Every number matches across dashboard tile, drill-down, map badge, report and `/reports/questions/`
- [ ] Demo script (≈ 20 min) and short version (≈ 5 min) rehearsed; screenshots captured
- [ ] `make ci` green; e2e E1–E8 green (E9 after P6.1)
- [ ] TODO.md P5.1–P5.5 ticked (and P6.1 for full M1)

Then ask for the Phase 6 prompts (scan & verify, enforcement, complaints & accidents).

## 12. Phase 6 runbook

### 12.1 Order

```
(after P5.1–P5.4)  P6.1 ──► P5.5 (demo, milestone M1) ──► P6.2 ──► P6.3 ──► Phase 6 review ──► Phase 7
```

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P6.1 Scan & verify | `p6.1-scan-verify` | Sonnet (Opus for offline sync if available) | yes | With `make dev-https`, scan a plate with your phone camera (verify page) and with the field app; airplane-mode test; tamper the QR link |
| P6.2 Enforcement | `p6.2-enforcement` | **Opus if available** | **mandatory** | Record a violation from the field app; confirm; fine → pay; suspend → QR shows SUSPENDED; appeal overturn reverses effects |
| P6.3 Complaints & accidents | `p6.3-complaints-accidents` | Sonnet | yes | File a public complaint from your phone via a plate's verify page; check the email code and status page; record an accident |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P6.1 | `P6.1-scan-verify.md` |
| P6.2 | `P6.2-enforcement.md` |
| P6.3 | `P6.3-complaints-accidents.md` |

### 12.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P6.1 | step 1 backend + tests | step 2 verify page | step 3 field app online (auth, scanner, result, sighting) | step 3 offline (queue, signature, snapshot) | steps 4–7 |
| P6.2 | step 1 models, seeds, FINE code + tests | step 2 services + effects + tests | steps 3–4 PDFs, API | step 5 field app violation | steps 6–8 UIs, docs |
| P6.3 | steps 1–2 models, services + tests | step 3 API + tests | step 4 public form + status page | step 4 officer queue, accidents, dashboard cards | steps 5–6 |

### 12.3 Extra review points for Phase 6

```
6) Public endpoints (verify, complaints, status) expose no personal data beyond what
   the prompt allows, are throttled, and have tests proving both.
7) Evidence and enforcement records are append-only; every action has legal_ref and audit.
8) Effects of actions (suspend, fine, seize, revoke, cancel) are reversible only through
   the defined paths (reinstate, appeal overturn, release) and are tested both ways.
9) Offline field data: client results are never trusted; server recomputes; no duplicates on sync.
```

### 12.4 Things only you can do in Phase 6

- Get DSCC's decision on fine amounts per violation (the Gazette has none) and enter them in Settings → Violation rules.
- Agree with DSCC who may suspend, seize or cancel (map to roles and ranks).
- Test the field app outdoors on a real phone with GPS; check readability of the result card in sunlight.
- Install the mkcert root certificate on your test phone for local HTTPS (instructions in README after P6.1).

### 12.5 Phase 6 exit check

- [ ] Phone camera → verify page (VALID / SUSPENDED / CANCELLED / INVALID QR) works; field app online and offline
- [ ] Violation → case → fine paid / suspension / seizure / appeal paths all work and show on profiles and dashboard
- [ ] Public complaint with email code routed to the right zone; accident register filled; reports show both
- [ ] `make ci` green; e2e E1–E9 green; TODO.md P6.1–P6.3 ticked

Then ask for the Phase 7 prompts (security hardening, performance, deployment, UAT and data migration → milestone M2).

## 13. Phase 7 runbook

### 13.1 Order

```
P7.1 ──► P7.2 ──► P7.3 ──► P7.4 ──► Pilot / go-live (milestone M2) ──► Phase 8
```

Phase 7 needs things from DSCC (servers, hostnames, certificates, backup storage, SMTP, merchant accounts, legacy records, retention periods). Start asking for them **when you start P7.1**, not at the end.

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P7.1 Security | `p7.1-security` | **Opus if available** | **mandatory — use a different model or an external reviewer** | Read the ZAP and scanner reports; click through every major screen under the new CSP; run `check_prod_safety` |
| P7.2 Performance | `p7.2-performance` | Sonnet (Opus for partitioning) | yes | Read baseline vs final k6 table; confirm the reference VM is similar to what DSCC will provide |
| P7.3 Deploy & ops | `p7.3-deploy-ops` | Sonnet | yes | Deploy to a staging VM yourself with `make deploy`; run `make restore-drill`; receive a test alert email; roll back once |
| P7.4 UAT & go-live | `p7.4-uat-golive` | Sonnet | yes | Import the sample legacy file, read the error report, roll back, re-import; read one role manual in Bangla end to end |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P7.1 | `P7.1-security-hardening.md` |
| P7.2 | `P7.2-performance.md` |
| P7.3 | `P7.3-deployment-operations.md` |
| P7.4 | `P7.4-uat-migration-training.md` |

### 13.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P7.1 | step 1 coverage test + fixes | steps 2–3 CI scanners, headers/CSP | steps 4–6 settings, prod safety, DB roles | step 7 PII rotation, ClamAV, retention | steps 8–10 privacy pages, threat model, docs |
| P7.2 | steps 1–2 perf data + baseline | step 3 partitioning | step 4 queries, indexes, N+1 | steps 5–6 servers, frontend budgets | steps 7–8 final run, docs |
| P7.3 | steps 1–2 images, compose, nginx/TLS | steps 3–4 keycloak prod, data services | step 5 backups + restore drill | step 6 monitoring | steps 7–10 pipeline, runbooks, staging |
| P7.4 | steps 1–2 import framework + tests | steps 3–4 import UI, templates | step 5 UAT docs | step 6 manuals, help | steps 7–9 runbooks, dry run |

### 13.3 Extra review points for Phase 7

```
6) Nothing in prod config depends on dev conveniences (mocks, demo users, MFA exemptions,
   public OSM tiles, Mailpit, DEBUG); check_prod_safety enforces each.
7) Migrations follow expand/contract so the previous release can still run (rollback-safe).
8) Backups are encrypted, off-host, and a restore has actually been performed.
9) Imports use the same validators/services as the app; nothing bypasses business rules.
10) Every runbook step was executed once on staging (evidence in the report).
```

### 13.4 Things only you can do in Phase 7

- Request from DSCC: servers/VMs (use the sizing guide), hostnames and DNS, TLS certificate (or approval for Let's Encrypt), backup storage on a separate host, production SMTP (or confirm Gmail/Workspace), payment merchant accounts, retention periods, legal review of privacy/terms, the official ward→zone mapping/colours/quotas, real fines, and the existing offline registration records.
- Keep the backup decryption key (age private key) offline with DSCC — never on the server.
- Organise UAT sessions with real DSCC staff per role; collect sign-off.
- Arrange an external penetration test if DSCC requires one (use `docs/security/PENTEST_GUIDE.md`).

### 13.5 Phase 7 exit check (milestone M2 — pilot ready)

- [ ] SECURITY.md §9 all ticked; scanners clean; `check_prod_safety` passes on staging/prod
- [ ] Performance targets met on the reference VM; partitions in place
- [ ] Staging and production deployed via `make deploy`; rollback and restore drill done; alerts working
- [ ] Legacy data imported and reconciled; UAT signed; manuals delivered; go-live checklist complete
- [ ] TODO.md P7.1–P7.4 ticked

Then ask for the Phase 8 prompts (AI assistant with a free open-source model).

## 14. Phase 8 runbook

### 14.1 Order

```
P8.1 (tools, no LLM) ──► P8.2 (Qwen via Ollama + Ask panel) ──► P8.3 (200 bn/en questions, model choice) ──► Milestone M3
```

The evaluation set is already in the repo: `docs/ai/eval/questions_v1.yaml` (+ `.csv` for reading). Read a few questions in each category before you start, and correct any Bangla wording you'd phrase differently **before** P8.3's first test-split run (after that, v1 is frozen).

| Prompt | Branch | Suggested model (for coding) | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P8.1 Tools | `p8.1-ai-tools` | Sonnet | yes | Read the router baseline (no LLM) per language; check a few Bangla template answers for naturalness |
| P8.2 Runtime & Ask panel | `p8.2-ai-runtime` | Sonnet (Opus for the orchestrator/guardrails if available) | yes | Pull a small Qwen 2.5, ask 10 questions in Bangla and 10 in English yourself; try the PII and "delete" refusals |
| P8.3 Evaluation | `p8.3-ai-eval` | Sonnet | yes | Read the comparison table; fill the human review sheet (Bangla quality 1–5) for 40 answers; agree the model decision |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P8.1 | `P8.1-assistant-tools.md` |
| P8.2 | `P8.2-local-llm-ask-panel.md` |
| P8.3 | `P8.3-evaluation-model-choice.md` |

### 14.2 Your model plan (Qwen 2.5 small → Qwen 3.5 9B)

1. In P8.2 start with a small Qwen 2.5 (`qwen2.5:1.5b` or `qwen2.5:3b`; `qwen2.5:7b` if your machine has the memory). Check exact tags in the Ollama library and with `ollama list`.
2. In P8.3 run the dev split in **template** and **hybrid** modes. Template mode often lets a small model score well, because the model only chooses the tool and parameters while the code writes the answer.
3. If the best Qwen 2.5 setup misses the targets (≥ 90% overall, ≥ 85% Bangla, 100% safety, 0 PII leaks), pull **`qwen3.5:9b`** (the 9B size is in the Qwen 3.5 series; Qwen 3 has 8B/14B) and repeat. Switching is one setting: `AI_MODEL`.
4. Hardware: small models run on CPU (slowly); a 9B model is much more comfortable with a GPU (roughly 8 GB VRAM or more for a 4-bit version). Measure latency on the actual DSCC server before deciding.

### 14.3 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P8.1 | steps 1–2 registry, guards + tests | step 3 tools (first 14) + tests | step 3 tools (rest) + tests | steps 4–5 normaliser, router, templates + tests | steps 6–9 coverage test, endpoints, docs |
| P8.2 | step 1 Ollama + settings | step 2 clients + mock | step 3 orchestrator + guardrails + tests | step 4 API | steps 5–8 UI, smoke, docs |
| P8.3 | steps 1–3 eval DB, runner, checkers + tests | step 4 baselines | step 5 improvement loop (repeat) | steps 6–8 test split, decision | steps 9–10 regression, docs |

### 14.4 Extra review points for Phase 8

```
6) The assistant can only read: no tool writes; no tool or answer contains NID, mobile,
   address or email; scope applies to every tool (tests prove all three).
7) Every number in an answer is traceable to a tool result (guardrail + tests).
8) Prompts, few-shot examples and lexicon use dev-split material only (anti-leak test).
9) Everything runs on DSCC's server; no external API calls for the assistant.
```

### 14.5 Phase 8 exit check (milestone M3)

- [ ] Ask panel answers in Bangla and English with sources; refusals and clarifications behave
- [ ] `docs/ai/EVALUATION.md` has the model × mode × language table on the test split; targets met (or ADR-025 explains the fallback)
- [ ] 0 PII leaks; safety items 100%; nightly regression green
- [ ] Human review of Bangla answers done
- [ ] TODO.md P8.1–P8.3 ticked

Then ask for the Phase 9 prompts (optional: GPS/telematics, EC NID, DNCC registry, BRTA).

## 15. Phase 9 runbook

### 15.1 Order

```
P9.3 (NID ownership + DNCC sharing)  ── can run any time after Phase 7
P9.1 ──► P9.2                         ── only if DSCC decides to use GPS
```

- **No EC or BRTA integration.** NID ownership is counted from DSCC's own records plus what owners declare and what DNCC shares later.
- **GPS is optional.** If DSCC doesn't adopt trackers, skip P9.1/P9.2; with `GPS_ENABLED=false` the system shows "GPS not enabled" wherever a tracked number would appear.

| Prompt | Branch | Suggested model | Review | Human checkpoint before merging |
| --- | --- | --- | --- | --- |
| P9.3 NID ownership & DNCC | `p9.3-nid-ownership-intercc` | Sonnet (Opus for the exchange signing if available) | **mandatory** (NID data) | Check the Owner profile card for 4 types of owner; run the counter check; export a file and confirm it contains only hashes and counts |
| P9.1 GPS ingestion (optional) | `p9.1-gps-ingestion` | Sonnet | yes | Run the simulator with 200 devices; watch "Tracked now"; switch the flag off and confirm everything disappears |
| P9.2 Geofencing (optional) | `p9.2-gps-geofence` | **Opus if available** | yes | Run the leave-zone and school-area scenarios; check one event becomes a violation draft for review; replay a track |

Kickoff: §6.3 with

| `<ID>` | `<FILE>` |
| --- | --- |
| P9.1 | `P9.1-gps-devices-ingestion.md` |
| P9.2 | `P9.2-geofencing-live-map.md` |
| P9.3 | `P9.3-nid-ownership-dncc-sharing.md` |

### 15.2 Chunks for free models

| Prompt | Chunk 1 | Chunk 2 | Chunk 3 | Chunk 4 | Chunk 5 |
| --- | --- | --- | --- | --- | --- |
| P9.1 | steps 1–2 flag, models, partitions | step 3 ingest + tests | step 4 registry UI | steps 5–6 Traccar profile, retention, metrics | steps 7–9 KPI, simulator, load |
| P9.2 | step 1 rules, model | step 2 engine + scenario tests | step 3 APIs | step 4 live map, replay | steps 5–7 KPIs, AI, docs |
| P9.3 | step 1 xhash, tables | step 2 summary service + refactor + consistency tests | steps 3–4 profile card, check page | step 5 exchange (export/import/API) | steps 6–8 reports, docs |

### 15.3 Things only you can do in Phase 9

- Ask DSCC whether GPS trackers will be used at all; if yes, share `docs/integrations/GPS.md` device requirements for procurement.
- Agree the inter-CC exchange key, file schedule and contacts with DNCC (draft points in `docs/integrations/INTERCC.md`); keep the key out of chat and git.
- Confirm the counting rule for other City Corporations (the prompt uses the larger of "declared" and "DNCC reported" to avoid double counting).

### 15.4 Phase 9 exit check (milestone M4)

- [ ] Owner profile and counter check show the same NID ownership count as limits, reports and the AI assistant
- [ ] Signed exchange file export/import works with a test DNCC key; tampered files rejected; sharing off by default
- [ ] (If GPS) simulator → events → alerts → violation drafts; live map and replay; flag off hides all
- [ ] `make ci` green; TODO.md P9.x ticked

---

## 16. All prompts at a glance

| Phase | Prompts | Milestone |
| --- | --- | --- |
| 0 Foundation | P0.1–P0.5 | M0 skeleton |
| 1 Core & masters | P1.1–P1.4 | |
| 2 Registry | P2.1–P2.4 | |
| 3 Applications & approval | P3.1–P3.6 | |
| 4 Revenue | P4.1–P4.3 | |
| 5 Insight | P5.1–P5.5 (+ P6.1) | **M1 demo** |
| 6 Field & enforcement | P6.1–P6.3 | |
| 7 Production readiness | P7.1–P7.4 | **M2 pilot** |
| 8 AI assistant | P8.1–P8.3 (+ 200 bn/en questions) | **M3 smart** |
| 9 Integrations | P9.1–P9.3 (GPS optional; no EC/BRTA) | **M4 connected** |

40 prompts in total. Run them in the order of each phase runbook; after every merge, update `TODO.md` and keep the review habit.
