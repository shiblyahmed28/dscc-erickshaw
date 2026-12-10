# INSTRUCTIONS — building the app with Claude Code

## 0. Where we stopped (2026-12-09) — read this first

**What the human asked for**
- "After finishing one phase you will continue to go to the next phase and for decisions use your best judgement and update everything in TODO.md, DECISIONS.md, STATUS.md, CHANGELOG.md. For sync with web-server you will use https://spectrumbd.net/erickshaw or the VM 36.255.69.12. … continue to do so until you finish up to phase M6.1. You will make git commit in every phase."
- "Just make sure that I can login from mobile app and develop accordingly." Login from the human's own phone comes first and must never be left broken on the live server.

**State**
- Done: M0.1–M1.3, committed and tested (`b38798a`). M0 and M1 audited; their 📱 items are the human's.
- M2.1 (file a case): built and committed, **full gate not finished**.
- The live server runs `b38798a`: sign-in and QR scan work there; case filing is not there yet. Backup taken before the upgrade: `/opt/dscc/backups/vm/20261209_092540`.
- Phone app for the live server: `~/Downloads/dscc-erickshaw-live-m1.apk` (also `mobileapp/dist/`, git-ignored). Its "মামলা দিন" button says "coming soon".

**To resume**, type in Claude Code: `Continue the mobile app from mobileapp/INSTRUCTIONS.md §0`. Then:
1. `make ci`, then `make e2e` (mains power). Watch the person test noted in `TODO.md` under M2.1.
2. Green → mark M2.1 done in `TODO.md` and `STATUS.md`, commit.
3. Upgrade the live server with that commit (back up first with `scripts/vm/backup.sh`; package from the commit, never from unfinished work; never `down -v`; leave `.env.prod` alone) and build a new live app file.
4. M2.2 (drafts in `docs/drafts/M2.2/`), then audit M2, then M3.1 onward to M6.1.

## 1. When to start

Start after **Revision X Phase 9 is finished** (`/phase-done X9`, tag `revision-X`). The app needs from Phase 9:
- the citizen next-step tracker (X9.4)
- the end-to-end-tested workflows (X9.1)
- the starter data (X9.2)

The app does not depend on Phase X10 or X11, but it shares one branch (`master`) and one working tree with them, so **they take turns, one session at a time** (root `TODO.md`, "Order of X10 and the mobile app"):
- M0.1 and M0.2 (Flutter only) any time;
- M0.3 after X10.2 (both change the Keycloak realm, `.env.example` and the ports);
- M1.2 onward after X10.1 (it changes roles and permissions; the app reads permission flags from the server);
- M6.1 after X10.6 (the VM is deployed).

Phase 9 is finished, so the order X9.1 … X9.2 no longer applies.

Before M0.1, on the laptop, follow `LOCAL_TEST_MANUAL.md` §1–§3: install Flutter, the Android SDK and the emulator. Do this yourself in the terminal; it needs `sudo`.

## 2. Which model for which sub-phase

| Sub-phase | Model | Why |
| --- | --- | --- |
| M0.1, M0.2 | Sonnet 5.5 | setup and theme |
| **M0.3** | **Opus 5.5** | Keycloak clients and backend authentication: security |
| **M1.1** | **Opus 5.5** | login for two roles, token refresh, session |
| M1.2, M1.3, M2.1, M2.2 | Sonnet 5.5 | officer screens on top of the core |
| M3.1, M3.2, M3.3 | Sonnet 5.5 | citizen screens on the existing citizen API |
| **M4.1** | **Opus 5.5** | the e-rickshaw registration wizard: many steps, drafts, silent chassis check |
| M4.2, M4.3, M5.1, M6.1 | Sonnet 5.5 | same patterns again; release and live test |
| M7.1 | Sonnet 5.5 | NFC tap; the server does the cryptography (needs X13.1–X13.3) |
| `/m-check` after each sub-phase | Sonnet 5.5 | independent check in a new session |
| `/m-audit` per phase | Sonnet 5.5; **Opus 5.5 for M1 and M4** | the phases with login and the registration wizard |

If Opus is short, run M0.3, M1.1 and M4.1 on Sonnet, and use Opus only for `/m-audit M1` and `/m-audit M4`.

## 3. One-time setup

1. Unzip the pack at the repository root (see `README_MOBILE.md`) and commit it.
2. Check that Claude Code sees the commands: type `/m-` in Claude Code. You should see `/m-where`, `/m-subphase`, `/m-check` and `/m-audit`.
3. Start the stack (`make up`), plug in the phone or start the emulator (`LOCAL_TEST_MANUAL.md` §4–§5), then run `make mobile-devices`.

## 4. The routine (every sub-phase)

| # | You do | In Claude Code |
| --- | --- | --- |
| 1 | New session (`/clear`); set the model from the table (`/model opus` or `/model sonnet`) | `/m-where` |
| 2 | Build | `/m-subphase M0.1` |
| 3 | Read the report. Do the **manual test** with `LOCAL_TEST_MANUAL.md`. Tell it the result: `Manual test M0.1 passed` or `Fix: <what you saw>` | — |
| 4 | New session, Sonnet | `/m-check M0.1` |
| 5 | After the last sub-phase of a phase: new session | `/m-audit M0` |

The order:

1. M0.1, M0.2, M0.3, then **audit M0**.
2. M1.1, M1.2, M1.3, then **audit M1**. The officer demo core works from here.
3. M2.1, M2.2, then **audit M2**.
4. M3.1, M3.2, M3.3, then **audit M3**.
5. M4.1, M4.2, M4.3, then **audit M4**. The citizen app is complete from here.
6. M5.1, then **audit M5**. The APKs are tested on the laptop.
7. Deploy the web system on the VM.
8. M6.1, then **audit M6**.
9. After X13.1–X13.3 are on the server: M7.1, then **audit M7**.

## 5. Working tips

- **One sub-phase per session.** Use `/clear` between sessions. `TODO.md` is the memory.
- **Screenshots help.** Take one with `adb exec-out screencap -p > shot.png` (or a scrcpy window capture), drag it into Claude Code, and say what is wrong.
- **Never paste passwords**, the SMS key or keystore passwords into the chat. Type them in the phone or the terminal.
- **Before each commit**, look at `git diff --stat` yourself. Only `mobileapp/`, `backend/apps/mobile/`, small `backend/apps/citizen/` additions, Keycloak config, the Makefile and docs should change.
- **If a session runs out**, start a new one, run `/m-where`, and continue the `[~]` sub-phase.
