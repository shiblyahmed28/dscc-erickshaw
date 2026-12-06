# INSTRUCTIONS — how to build this app with a free AI model in Kilo Code

This guide is for **you**, the human. The AI reads `AGENTS.md`, the prompts and the commands by itself; you start each step with one short command and do the manual tests on the phone.

## 1. Which free model to use

Free models change often, so check the model list in Kilo Code before you start. As of 1 December 2026:

| Use it for | Model (as named in Kilo / OpenRouter) | Why |
| --- | --- | --- |
| **Building** (`/m-subphase`) | **NVIDIA Nemotron 3.5 Super VL (free)** | Kilo ranks it the strongest free code-agent model. It has 1M context, so it can read all the docs at once. It can **see images**, so you can paste a screenshot of a broken screen. |
| **Checking and audits** (`/m-check`, `/m-audit`) | **NVIDIA Nemotron 3 Ultra (free)** | It is built for long agentic work and reasoning. Using a **different model** for checking gives a real second opinion. |
| Backup when one is busy or gone | **Baidu ERNIE-5.5-Flash-Preview (free)** or **Google Gemma 4 31B (free)** via OpenRouter | Both are good at coding with long context. Gemma also sees images. |

Advice:
- **Free models may keep your prompts** for training or logging. Never paste passwords, `.env` values or `admin_credentials.md` into the chat. Type them only on the phone or in the browser.
- **Use your Claude account for the two hardest steps.** M0.3 (Keycloak and backend auth) and M1.1 (login) touch security settings. If the free model fails one of them twice, run that one sub-phase with Claude Code. The prompts work the same there: say "Follow `.kilo/commands/m-subphase.md` for M0.3".
- **Stay on one model for a whole sub-phase.** Switch only between sub-phases, or when you change from building to checking.

## 2. One-time setup

1. Unzip the pack into the repository root (see `README_MOBILE.md` at the root). You get `mobileapp/` (docs and prompts) and `.kilo/commands/` (the four commands).
2. Install the tools in `mobileapp/README.md` §2 and run `flutter doctor` until Android shows ✓.
3. Open the **repository root** in VS Code (not only `mobileapp/`), because some sub-phases also change the backend.
4. Set up Kilo Code:
   - Sign in, then choose the model (Settings → Providers / Model): Nemotron 3.5 Super VL (free) for building.
   - **Auto-approve:**
     - Allow: read files; write files in the workspace; run commands `flutter`, `dart`, `make`, `adb`, `git status`, `git diff`, `git log`, `git add`, `git commit`.
     - Ask first: `git push`, `docker`, anything with `rm`.
     - Never allow: `git push --force`, `git reset --hard`, `docker compose down -v`.
   - Type `/` in the chat. You should see `m-where`, `m-subphase`, `m-check` and `m-audit`. If they are missing, check that `.kilo/commands/` exists at the root and reload VS Code.
5. Start the DSCC stack: `make up`. Plug in the phone and run `adb devices`.

## 3. The routine (repeat for every sub-phase)

| # | You do | In Kilo Code |
| --- | --- | --- |
| 1 | Open a **new chat** with the builder model | `/m-where` (shows the next command) |
| 2 | Start building | `/m-subphase M0.1` |
| 3 | Answer a question if it asks one; otherwise wait. Read its report | – |
| 4 | Do the **Manual test** from the report on the phone. Write the result in `mobileapp/TODO.md` under the sub-phase ("Manual test: passed 02-12-2026"), or tell the AI what failed: `Fix: on the scan screen the torch button does nothing. Re-run Verify and commit with Refs: M1.2.` | – |
| 5 | Open a **new chat**, switch to the checking model | `/m-check M0.1` |
| 6 | Read the check report. If it fixed things, repeat your manual test | – |
| 7 | When the last sub-phase of a phase is checked: **new chat**, checking model | `/m-audit M0` |
| 8 | Do the manual tests listed in `mobileapp/docs/audits/audit-M0.md`. The phase is done when the audit says PASSED | – |

Order: M0.1 → M0.2 → M0.3 → **audit M0** → M1.1 → M1.2 → M1.3 → **audit M1** (now the demo core works) → M2.1 → M2.2 → **audit M2** → M3.1 → M3.2 → **audit M3** → M4.1 → **audit M4** → (deploy the system on the VM with X10.6) → M5.1 → **audit M5**.

`TODO.md` is the memory between chats. Every command reads it at the start and updates it at the end. If a chat dies, open a new one and run `/m-where`.

## 4. Making a free model do good work

- **New chat for every command.** Long chats make free models forget the rules.
- **Do not ask for two sub-phases at once.**
- **Insist on real output.** If the report says "tests pass" without numbers, reply: `Paste the real output of make mobile-check.`
- **Screenshots help.** With a vision model, take a phone screenshot (`adb exec-out screencap -p > shot.png`), attach it, and say what is wrong.
- **When it goes in circles:** after 3 failed attempts on the same error, say `Stop. Explain the cause and give two options.` If it is still stuck, switch to the backup model or Claude for that sub-phase.
- **When it builds too much:** `Remove <thing>; it is not in this sub-phase (see "Not in this sub-phase"). Re-run Verify.`
- **When it forgets to update the docs:** `Do Step 9 of /m-subphase now.`
- **Before each commit,** look at `git diff --stat` yourself. Only `mobileapp/` should change, plus `backend/apps/mobile/` and the files the prompt names.

## 5. Useful messages

```
/m-where
/m-subphase M1.2
/m-check M1.2
/m-audit M1
Fix: <what you saw on the phone>. Re-run Verify, update TODO.md, commit with Refs: <ID>.
Continue the sub-phase that is [~] in TODO.md. Show git status first.
Stop. Explain the cause and give two options.
```

## 6. Demo-day checklist (after M4.1)

1. Run `make up` and wait until it is healthy.
2. Phone on USB (`adb reverse …`) or on the same Wi-Fi with the Wi-Fi APK.
3. Sign in once before the audience arrives (the session lasts the whole demo).
4. Have a printed demo QR, a citizen account for the payment step, and `DEMO.md` open.
