# Phase X10 — rows for `docs/prompts/X_PLAYBOOK.md` Part C, order, exit check

**Order after Revision X (tag `revision-X`):** X10.1 → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7 → then phase M (mobile app, `mobileapp/`, Kilo Code) → M5.1 against the VM. X10.8 (local AI model for the chatbot) is planned later; no prompt yet.

| # | ID | Title | Model | Needs done | Review |
| --- | --- | --- | --- | --- | --- |
| 39 | X10.1 | Roles and permissions: custom roles, zones, menu visibility, RBAC test | Sonnet (Opus if budget) | X9.2 | ★ independent session |
| 40 | X10.2 | All ports from `.env`; nidmock on port 8030 with a new look | Sonnet | X10.1 | self |
| 41 | X10.3 | Full audit X0.1–X10.2, browser walk, all tests green | Sonnet; Opus for blocks A3 and A6 | X10.2 | it is the review |
| 42 | X10.4 | Demo data container (`--profile demo`); roles and admins always seeded | Sonnet | X10.3 | self |
| 43 | X10.5 | Help chatbot without an AI model | Sonnet (or a free model + Sonnet check) | X10.4 | self |
| 44 | X10.6 | VM deployment guide for spectrumbd.net (the human deploys) | Sonnet | X10.5 | self; the human follows it |
| 45 | X10.7 | Real SMS and OTP test from the laptop | Sonnet | X10.6 | the human's live checks |

Prompt files: `docs/prompts/X10.<n>-*.md`. Use the same Part C row layout as rows 1–38 (Prompt file, Model, Needs done, Extra instruction, Say no to, You check, Independent review, commands).

**Part D — Phase X10 exit check:**
- [ ] A custom role with zones controls menus, pages and API; Reviewer merged into Officer; endpoint-walk test green.
- [ ] Every port from `.env`; nidmock on its own port.
- [ ] X10.3 audit report complete; `make ci` green; `make e2e` green twice.
- [ ] Base stack seeds roles and admins; `--profile demo` adds the demo data.
- [ ] Chatbot answers in Bangla and English and gives the citizen's next steps.
- [ ] Deployment guide rehearsed locally; the human deployed on the VM.
- [ ] Real SMS and OTP checked on the laptop and on the VM.
- [ ] Tag `phase-X10` pushed.
