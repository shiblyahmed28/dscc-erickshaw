# Review XR-6 — close of the XR pass (full `make ci` and `make e2e`)

Run 2026-12-07 (Sonnet 5.5) on `master`, after `make migrate` (nothing to apply) and `make seed`. Every run went through `make`
(performance mode, 8 threads, 31 GB, no container limit; AGENTS.md §10a).

| Gate | Result |
| --- | --- |
| `make ci` (hygiene, lint, migrations, docs check, homepage check, backend + coverage, frontend, build) | **green**: backend **3446 passed, 4 skipped** in 26 min 40 s, coverage **93.67 %** (gate 80 %); frontend **820 passed** (129 files); build ok |
| `make e2e` with `OTP_MAX_PER_IP_PER_HOUR=200` | **62 passed, 1 failed** (`licensing.spec.ts`, owner X9.1) |

Before XR-0 the same suite was `28 failed, 3353 passed, 11 errors`: the order-dependent leaks are gone.

## Found and fixed
1. **`make ci` could not pass: `infra/scripts/parallel-lint.sh` used `set -o pipefail`** under dash (the backend container's `sh`): `Illegal option -o pipefail`, so `make lint-be` always failed. Now `set -u` (the script has no pipes). The containers were recreated (single-file bind mount).
2. **Five e2e specs failed with `422 CONTACT_INVALID`.** X8.2 made the sign-up page start on SMS; the specs typed e-mail addresses. New helper `chooseCodeChannel` (`helpers.ts`) used by `registerCitizen` and `auth-citizen.spec.ts`.
3. **`driving-exam.spec.ts`** never published exam slots ("an open exam slot"): it now publishes them through the bulk route.
4. **`enforcement-qr.spec.ts`** expected `/qr/` (the real QR route is `/q/`) and signed the owner up and linked by NID, but the counter issue already creates and links the owner's account (a second link is refused, correctly). It now signs in as that account (`signInCounterOwner`, `workflow-helpers.ts`).
5. **`licensing.spec.ts`** called a route that does not exist (`/person/people/`) and created the licence application as staff (403). The dead call is gone and a citizen creates the application.

## Red, explained
- **`licensing.spec.ts` (1 failure) — owner X9.1.** After the citizen creates the application the spec still reads it as staff before it is submitted (404 by scope) and never fills the company form, uploads the papers or submits. `manufacturer.spec.ts` walks that whole flow and is green; X9.1 must give the licensing spec the same citizen steps.

## Test-environment lessons (for X9.1)
- The sign-up routes allow 60 requests an hour from one address; repeated runs hit 429. Never run the full suite more than twice an hour.
- The seed has three licensed garages with 20 places each. About ten full runs filled all 60 places and every registration spec failed with "the seed has a licensed garage with a free place". I raised the capacity of those three **sample** garages to 200 on the dev database. X9.1 should make the specs self-sufficient (their own licensed garage or capacity) instead of draining the seed.
- Do not edit files while `make ci` runs: the hygiene hook counted two doc edits as "files modified" and failed the run.

⚠️ Needs you: the manual tests listed in `TODO.md` (X2–X8.2, H1) are still pending; the licensing e2e rewrite and the garage capacity (X9.1).
