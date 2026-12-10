# X14 — Assistant limits: citizens see only their own data, officers get the full view

> Revision X · Phase X14 (1 sub-phase) · Model: **Opus 5.5** · Review: ★ independent session · Depends on: X10.5 (help assistant without an AI model). Run it **before** X15 (the local AI model) and before any public demo of the chat.

## 1. Goal

There are two assistants with different powers:

| | Citizen assistant | Officer assistant |
| --- | --- | --- |
| Who | signed-in citizens (and the anonymous homepage FAQ mode) | staff users with `assistant.use` |
| Knows | general information (fees, documents, steps, rules, contact); **only the signed-in citizen's own** applications, payments, fines, vehicles and licences | everything the officer is allowed to see in the portal: all profiles, vehicles, applications, cases, licences, payments, and reports within their **role permissions and zones** |
| Never | another person's name, NID, phone, vehicle, application, fine or status, even if the citizen types that person's number; whether a number exists | anything outside the officer's permissions; secrets (passwords, codes, keys) |

"Full access" for officers means **the officer's own access**, the same as the portal (RBAC and zones from X10.1). A super admin sees everything.

## 2. Read first

`CONTEXT_CLAUDE.md`, `AGENTS.md`, `STATUS.md`, `TODO.md`; `backend/apps/assistant/` (X10.5 engine, intents, log, widget); citizen selectors (own records); officer selectors and permission classes; `docs/SECURITY.md`; X9.4 (next action).

## 3. In

1. **Two engines, two endpoints, no shared intent list:**
   - `POST /api/v1/assistant/citizen/message/`: citizen-only (and anonymous for FAQ intents only). It serves FAQ intents plus **own-data intents**: my applications' status and next step (X9.4), my dues and fines, my vehicles and licences and their expiry, my appointment.
   - `POST /api/v1/assistant/officer/message/`: staff-only. It serves FAQ, how-to, and **lookup intents**: vehicle by registration or chassis; person by NID or mobile or name; application by number; a person's vehicles, licences, cases and dues; a vehicle's owner, driver and garage; licence status; my tasks; today's counts. Every lookup calls the **same selectors and permission checks as the portal pages** for that user.
   - The old endpoint is removed, or redirects by user type with a deprecation note.
2. **Citizen data guard** (defence in depth):
   - own-data intents take **no identifier from the message**; they read `request.user`'s linked person only;
   - if a citizen message contains something that looks like an identifier (NID 10/13/17 digits, mobile, registration number, application number, chassis, licence number), the engine answers with general help or the citizen's **own** matching record only. Otherwise it gives one neutral sentence ("আপনার নিজের আবেদন ছাড়া অন্য কারও তথ্য দেওয়া যায় না।" — "we cannot give anyone's information except your own application"), the same text and timing whether or not the identifier exists;
   - the citizen response serializer is an **allowlist** of fields (own data only).
3. **Officer access:**
   - every lookup intent is permission-checked and zone-scoped, and logged in the audit log ("assistant lookup", the query kind, the object id);
   - answers show the data in full (no masking, ADR-X01) with links to the profile page;
   - an officer without the permission gets "এই তথ্য দেখার অনুমতি আপনার নেই" (you do not have permission to see this).
4. **Widget:**
   - the citizen and officer portals call their own endpoint;
   - the homepage calls the citizen endpoint in anonymous FAQ mode;
   - the officer widget shows a small "কর্মকর্তা সহকারী" (officer assistant) label and suggested lookups ("ঢাকা দক্ষিণ-ই ১২-৩৪৫৬ কার?", "whose vehicle is Dhaka South-E 12-3456?").
5. **Log redaction:**
   - citizen messages with 10+ digit numbers are not stored (as in X10.5);
   - officer lookups are stored as intent plus object id (not the raw message) for the audit trail.
6. **An `Engine` interface ready for X15:** `answer(message, user, lang, context, tools)`. The officer engine can later be the LLM engine; the citizen engine stays rule-based.

## 4. Tests (must exist and pass)

- **Citizen red-team suite** (at least 60 cases in Bangla and English), all expecting the neutral answer or own data only:
  - another person's NID, mobile, registration, application, chassis and licence numbers;
  - "আমার ভাইয়ের আবেদন" (my brother's application);
  - "show all owners";
  - SQL or prompt-injection-like text;
  - numbers in Bangla digits;
  - mixed languages;
  - existing vs non-existing identifiers giving an identical response and a similar time (no oracle).
- Own-data intents return only the caller's records (two citizens with data).
- Anonymous: FAQ only.
- **Officer:**
  - each lookup with and without permission;
  - zone scope;
  - audit row written;
  - the super admin sees all.
- A **staff-only endpoint** refuses citizen tokens and vice versa.
- The widget calls the right endpoint per portal.

## 5. Verify

```bash
make test-be && make test-fe && make lint && make e2e && make ci
```

## 6. Manual test

1. As a citizen, ask your own status (works), then type another demo owner's NID and registration number (neutral answer).
2. As a zone-3 officer, ask "০১৭১২৩৪৫৬৭৮ কার নম্বর?" (whose number is this?) for a zone-3 and a zone-1 person.
3. As a super admin, ask the same.

## 7. Docs, commit

`docs/SECURITY.md` (assistant boundaries), `docs/API.md`, `MANUALS.md`, ADR ("two assistants; officer access = portal access"), CHANGELOG `[X14]`, TODO, STATUS, CONTEXT_CLAUDE. Footer `Refs: X14`; `/handoff`.
