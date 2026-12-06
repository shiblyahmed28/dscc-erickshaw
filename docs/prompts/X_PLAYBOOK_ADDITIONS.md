# Additions to `docs/prompts/X_PLAYBOOK.md` (paste into Part C after row 36, and update the execution order)

**New execution order (end of the list):** … → X8.2 → **XR (review blocks XR-0 … XR-6)** → X9.1 → **X9.3 → X9.4** → X9.2.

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

**Row 36 (X9.2):** change "Needs done" from X9.1 to **X9.4**. X9.2 stays the last sub-phase (it tags `revision-X`).

**Phase X9 exit check (Part D), add:** citizen accounts manageable with Keycloak and the database in step; every application type shows a tracker and a next step.
