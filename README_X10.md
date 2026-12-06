# Phase X10 and the updated mobile pack — how to use

Do this **after** the XR review blocks and X9.1 → X9.3 → X9.4 → X9.2 (tag `revision-X`).

## 1. Install (terminal, on master, tree clean)

```bash
unzip -o ~/Downloads/dscc-X10-and-mobile-pack.zip -d .
git status     # new: docs/prompts/X10.*, X10_PLAYBOOK_ADDITIONS.md, README_X10.md; changed: mobileapp/*, .kilo/commands/*, README_MOBILE.md
```

The mobile app is not built yet, so replacing `mobileapp/` and `.kilo/commands/` loses nothing.

## 2. First session (Sonnet), housekeeping

```
/resume
1) Add Phase X10 from docs/prompts/X10_PLAYBOOK_ADDITIONS.md to docs/prompts/X_PLAYBOOK.md
   (Part C rows in the same layout as rows 1–38, the order, Part D), and to TODO.md and STATUS.md.
   Then delete X10_PLAYBOOK_ADDITIONS.md.
2) Make /subphase, /where, /phase-done and /audit-phase accept two-digit phases:
   X10.1 … X10.7 and phase X10 (check that "X10.1" is never read as "X1").
3) Commit the updated mobileapp/ pack and .kilo/commands as "docs(mobile): pack update, M5.1 live server".
No code changes. Refs: X10. Then /handoff.
```

## 3. Run X10

| Step | Session | Message |
| --- | --- | --- |
| X10.1 | `/clear` → `/resume` (Opus if you have budget, else Sonnet) | `/subphase X10.1` |
| review | new session | `Review X10.1 independently: phase-reviewer on commits "Refs: X10.1"; fix high/medium with tests.` |
| X10.2 | Sonnet | `/subphase X10.2` |
| X10.3 | one session per block: A1, A2, A3 (Opus), A4, A5, A6 (Opus) | `Run block A1 of docs/prompts/X10.3-full-audit.md` … |
| X10.4 | Sonnet | `/subphase X10.4` |
| X10.5 | Sonnet, or a free model then `Check X10.5 against its prompt` in Sonnet | `/subphase X10.5` |
| X10.6 | Sonnet | `/subphase X10.6` — then **you** deploy on the VM by hand with `docs/DEPLOY_VM_GUIDE.md` |
| X10.7 | Sonnet; you type the SMS key into `.env` yourself | `/subphase X10.7` |
| close | Sonnet | `/phase-done X10` |

## 4. Then the mobile app (Kilo Code, free models)

Follow `mobileapp/INSTRUCTIONS.md`: M0.1 … M4.1 on the laptop (with phase audits), then **M5.1** points the app at `https://spectrumbd.net/erickshaw/` on the VM: officers sign in with their VM accounts and scanning a QR opens that profile from the VM's data.

What changed in the mobile prompts after review:
- officer-only rule written into every prompt (citizen app later);
- permission codes read from the registry (roles change in X10.1);
- ports from `.env` (X10.2);
- HTTP allowed only for local servers; HTTPS with normal certificate checks for the live server;
- QR parser handles `https://spectrumbd.net/erickshaw/officer/q/<token>`;
- new **M5.1 — connect to the live server**, with a `make mobile-apk-live` target and a live-server demo.

X10.8 (local AI model for the chatbot) has no prompt yet, as you asked.
