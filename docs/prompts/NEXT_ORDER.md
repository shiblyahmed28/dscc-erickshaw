# What to run next, in order (from 10 Dec 2026)

**Done:** X0.1 to X10.6 (Revision X tag `revision-X`; X10.1 to X10.6) · H1 · mobile M0.1 to M2.1 (the M2.1 full gate is still open).

Two tracks take turns on `master`: **A** (web system) and **M** (mobile app). Never run both at the same time in the same folder.

## Track A — web system

| # | Step | Prompt | Model | Notes |
| --- | --- | --- | --- | --- |
| A1 | **X10.7** real SMS and OTP test | `X10.7-real-sms-otp-test.md` | Sonnet | You type the sendmysms.net key into `.env` yourself. |
| A2 | **Close X10:** independent review of X10.1 (`phase-reviewer`, `Refs: X10.1`), then `/phase-done X10` and `/audit-phase X10`; deploy the current master to the VM (`DEPLOY.md`) | — | Sonnet | The VM still runs `b38798a`. |
| A3 | **X14** assistant limits | `X14-assistant-scope.md` | **Opus** + ★ review | Security first: do it before any public demo of the chat. |
| A4 | **X12.1 → X12.7** three UI styles and the Appearance editor | `X12-ui-three-styles.md` | X12.5 **Opus**; X12.2 and X12.5 ★ review; rest Sonnet | DSCC's priority. |
| A5 | **X13.1 → X13.5** smart plates and chassis chips | `X13-secure-plates-and-chassis-chips.md` | X13.1 and X13.2 **Opus** + ★; rest Sonnet | Built with the simulator; order chips and sample plates in parallel. |
| A6 | *optional* **X10.8** Homepage management | `X10.8-homepage-redesign.md` | Sonnet | Now after X12 (the look comes from X12.6). |
| A7 | *optional* **X15.1 → X15.3** local AI for officers | `X15-local-ai-officer-assistant.md` | X15.2 **Opus** + ★; rest Sonnet | Needs X14. |
| A8 | *optional, last* **X11** final review | `X11-final-review.md` | Sonnet; **Opus for F2** | After everything else, including the mobile app. |

## Track M — mobile app (`mobileapp/`)

| # | Step | Prompt (`mobileapp/docs/prompts/`) | Model |
| --- | --- | --- | --- |
| M-a | **M2.1 gate:** finish its full `make ci` and `make e2e`, then `/m-check M2.1` and `/m-audit M2` after M2.2 | — | Sonnet |
| M-b | **M2.2** officer home, search, cases, tasks | `M2.2-…` | Sonnet |
| M-c | **M3.1 → M3.3** citizen sign-up, applications, payments | `M3.*` | Sonnet; `/m-audit M3` |
| M-d | **M4.1 → M4.3** citizen applications, vehicles, licences | `M4.*` | M4.1 **Opus**; `/m-audit M4` with **Opus** |
| M-e | **M5.1** release and local test | `M5.1-…` | Sonnet |
| M-f | **M6.1** live test against the VM | `M6.1-…` | Sonnet; needs A2 (VM up to date) |
| M-g | **M7.1** NFC tap for plates and chassis chips | `M7.1-…` | Sonnet; needs **X13.1–X13.3** (A5) |

## How the tracks fit together

1. **Now:** A1 → A2 → A3, with M-a and M-b between sessions.
2. **Then:** A4 (X12). Once DSCC chooses the default style, the mobile citizen screens (M3 onward) should match it. Ask for a mobile mockup in that style before M3.1, or accept the current mobile look for now and restyle it later; Flutter colours live in one theme file.
3. **Then:** A5 (X13) while M3 and M4 run; M7.1 right after X13.3.
4. **Last:** optional A6 and A7, then M5.1 and M6.1, then optional X11.

**Rule for everything built after X12:** new pages and widgets (X13, X14, X15, X10.8) use only the shared tokens and components, so they work in all three styles. Their tests run under `classic` and `poth` at least.

## Installed (2026-12-10)

The prompt pack is in the repository, and the playbook, slash commands and trackers know the new IDs. `X10.8` now comes after X12 and `X11` is last. The pack added X12 (three styles), X13, X14, X15, M7.1 and the two new mockups.
