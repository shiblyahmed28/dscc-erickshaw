---
description: DSCC Officer app — build one sub-phase (build, check, test, fix, verify again, record, commit)
agent: code
---

# Build one sub-phase of the DSCC Officer app

The sub-phase ID is the text written after this command (for example `M1.2`). If there is none, use **Next sub-phase** in `mobileapp/STATUS.md` and say which one you chose.

Work through the steps **in order**. Do not skip a step. Write a short line to the human after each step ("Step 3 done: …").

## Step 1 — Load

Read these files completely:
- `mobileapp/AGENTS.md`
- `mobileapp/STATUS.md`
- the sub-phase part of `mobileapp/TODO.md`
- the prompt file `mobileapp/docs/prompts/<ID>-*.md`
- every file in the prompt's "Read first" list

## Step 2 — Pre-flight (stop and ask if one fails)

- `git branch --show-current` is `master`.
- `git status --short` is empty. If it is not empty, show the changes and ask whether to continue or discard them.
- The sub-phase in "Depends on" is `[x]` in TODO.md.
- This sub-phase is not already `[x]`.

## Step 3 — Plan

Write a plan of at most 15 lines:
- the files to create or change, in order
- the tests to write
- the backend changes, if the prompt says backend

Check the plan against the prompt's **Not in this sub-phase** list and `mobileapp/AGENTS.md`, and remove anything outside the scope.

Show the plan, then continue without waiting.

Mark the sub-phase `[~]` in TODO.md and set "In progress" in STATUS.md.

## Step 4 — Build

Follow the prompt's Steps one by one.
- After each step, run the closest test: `cd mobileapp && flutter test test/features/<f>` or `make test-be`.
- Add packages only with `flutter pub add`.
- Never edit generated files by hand.

## Step 5 — Check against the prompt

Go through the prompt's **Acceptance checklist** item by item. For each ID:
- open the code that implements it
- write `✅ <ID> <file:line or test name>` or `❌ <ID> <what is missing>`

Also confirm that every file in "Files to create or change" exists or was changed, and that every test in "Tests to write" exists.

## Step 6 — Test

Run every command in the prompt's **Verify** section and read the output.

## Step 7 — Fix

Fix every ❌ from Step 5 and every failure from Step 6. Never delete or weaken a test. If the same failure remains after 3 honest attempts, stop and explain:
- the cause
- two options

## Step 8 — Verify again

Repeat Steps 5–7 until all items are ✅ and all Verify commands pass. Keep the final real output.

## Step 9 — Record

Update the docs the prompt lists in "Update docs":
- `mobileapp/TODO.md`:
  - tick the passing IDs
  - mark the sub-phase `[x]` only if every item is ✅. Items marked 📱 (need a real phone) do not block this: write "📱 waiting for human" next to them
  - "Built by: <model name>"
  - fill in Gaps, Bugs and "Manual test: waiting for human"
  - set "Current sub-phase" to the next one
- `mobileapp/STATUS.md`:
  - the Now table
  - the progress `n/11`
  - one session-log line
- `mobileapp/CHANGELOG.md`
- `mobileapp/DECISIONS.md` (only if you decided something)
- `mobileapp/API.md`: change the endpoint status from PLANNED to REAL when you built it

## Step 10 — Commit

1. `git add` only the files of this sub-phase.
2. Commit with the message `feat(mobile): <summary>` and the footer `Refs: <ID>`.
3. Push only if `git remote -v` shows a remote.

## Step 11 — Report

Use the report format in `mobileapp/AGENTS.md` §10, including the manual-test steps for the human.

End with:
- "Start a new chat and run `/m-check <ID>`."
- If this was the last sub-phase of a phase: "Then run `/m-audit M<n>` in another new chat."
