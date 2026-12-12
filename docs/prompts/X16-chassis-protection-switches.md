# X16 — Chassis protection switches in Master Settings

> Revision X · Phase X16 (1 sub-phase) · Model: **Opus 5.5** · Review: ★ independent session (`/clear`, then a check against this prompt) · Depends on: X5.4 (chassis protection), X10.1 (roles), X12 (the settings page must work in all three UI styles), X13 (the chip check becomes one of the switches). Run after X14.

## 1. Goal

Today every chassis protection from X5.4 is always on. DSCC wants to choose:

- **Each protection is a tick box** in Master Settings → Chassis. The administrator can tick none, one or several.
- **With no protection ticked,** the system only checks that the chassis number **exists** in the chassis master (approved by DSCC, free, not used). If it exists, the application takes it. If it does not exist, the application is blocked.
- **A separate setting, "Allow chassis numbers that are not in the system",** lets an application go ahead with a chassis number that is not in the master (the manufacturer never added it). The application is accepted but carries a clear **flag**: "Chassis number not found in the system". Officers see the flag at every step and the approver decides at the end.

Some things are **never switchable**, because switching them off would break the register itself (§3.3).

## 2. Read first

- `CONTEXT_CLAUDE.md`, `AGENTS.md`, `STATUS.md`, `TODO.md`
- `docs/BUSINESS_RULES.md` §6d-4 (Chassis protection, X5.4), the R3.1–R3.2 chassis rules, and the counter draft rules (P2.3, X2.2)
- `docs/DECISIONS.md`: ADR-X44, ADR-R006, ADR-R-016, ADR-R-020
- `backend/apps/core/settings_registry.py` (how settings are registered, versioned and grouped; the chassis settings live in the manufacturer module since X9.1 H.4)
- `backend/apps/fleet/chassis_services.py`, `sales.py`, `chassis_views.py`, `portal_views.py`, `enums.py` (`ChassisSource`, `FreezeReason`)
- `backend/apps/workflow/chassis_review.py`, `steps.py`, `services.py`, the automatic checks (AGE, NID_LIMIT, CHASSIS_FREE, DUPLICATE …), and the approver's add-to-master decision (`ChassisDecision`)
- `backend/apps/citizen/views.py` and `serializers.py` (chassis claim by number + sale code)
- `backend/apps/compliance/` (inspection: part-number match, `INSPECTION_SERIALS_REQUIRED`)
- Frontend: Master Settings page, citizen apply wizard (chassis step), counter wizard (chassis step), application detail (chassis review block), approval page
- X13 code: the chip models, the inspection chip step, the three-way check, and `docs/BUSINESS_RULES.md` (X13 chapter)

## 3. In

### 3.1 The switches

Add a group **"Chassis protection"** to Master Settings → Chassis. Each line is a tick box with one sentence of Bangla and English help. Every change is versioned and audited like any other setting.

| Setting | What it does when ticked | Default |
| --- | --- | --- |
| `CHASSIS_PROTECT_SALE_CODE` | The applicant must give the one-time sale code (or be the buyer recorded by NID) to pick a chassis. When unticked, the chassis is found **by its number only**. | ticked |
| `CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS` | Repeated wrong sale codes freeze the chassis (`CHASSIS_FAILED_ATTEMPTS_FREEZE`, `CHASSIS_FAILED_WINDOW_HOURS`). Shown only while the sale-code switch is ticked. | ticked |
| `CHASSIS_PROTECT_FREEZE_ON_DUPLICATE` | An application whose chassis or motor number already belongs to another vehicle freezes the chassis. When unticked, the duplicate is still **flagged** and still never creates a second vehicle (§3.3), but the chassis is not frozen. | ticked |
| `CHASSIS_PROTECT_QUOTA` | Each chassis the manufacturer enters takes one place in the model licence quota. When unticked, entry is not limited by quota (the quota is still counted and shown). | ticked |
| `CHASSIS_PROTECT_COMPONENTS` | Motor, controller, battery and speedometer serials and the chassis plate photo are required at entry (`CHASSIS_COMPONENTS_REQUIRED`). | ticked |
| `CHASSIS_PROTECT_MANUFACTURER_LICENCE` | A chassis is selectable only if its manufacturer's licence is valid. | ticked |
| `CHASSIS_PROTECT_INSPECTION_SERIALS` | The inspector must answer match / differs for each recorded part number, and a mismatch fails the inspection (`INSPECTION_SERIALS_REQUIRED`). | ticked |
| `CHASSIS_PROTECT_CHIP` | (X13) The chassis chip must be read and must match at inspection, and the chip is required at chassis entry. | ticked |

Also add:

| Setting | Meaning | Default |
| --- | --- | --- |
| `CHASSIS_ALLOW_UNKNOWN` | "Allow chassis numbers that are not in the system." When ticked, an applicant (online or at the counter) may type a chassis number that is not in the master, plus the motor number, manufacturer name, model, colour, year and seats. The application is accepted with the flag `CHASSIS_NOT_IN_MASTER`. | **unticked** |

The existing settings that a switch controls (`CHASSIS_FAILED_ATTEMPTS_FREEZE`, `CHASSIS_SALE_CODE_LENGTH`, `INSPECTION_SERIALS_REQUIRED` …) stay where they are. Show them indented under their switch, and grey them out when the switch is off.

**One "Turn all protection off" button** unticks every protection switch in one versioned change, after a confirm dialog that lists exactly what will stop being checked. There is no "turn all on" magic: the administrator ticks what they want.

### 3.2 Where each switch is read

Make **one module**, `apps/fleet/chassis_policy.py`, the only place that reads these settings:

- `policy.active()` returns a frozen dataclass of the switches. It reads the setting **once per request or transaction** and is passed down, so a setting changed half-way through a submit cannot mix two policies.
- Every existing check calls the policy instead of assuming "always on":
  - sale-code claim in the citizen and counter flows;
  - the failed-attempt counter and freeze;
  - the duplicate freeze;
  - quota at chassis entry;
  - components required at entry and at submit;
  - manufacturer-licence validity at selection;
  - inspection serials;
  - the chip check (if X13 exists).
- No `if settings…` for chassis protection anywhere else. Add a test that greps the code for the old direct reads and fails if one remains.
- Move X13's chip-required checks (chassis entry, inspection, three-way plate check) behind `CHASSIS_PROTECT_CHIP`. With it off, a chip that is present is still read and shown, but a missing or unread chip does not block.

### 3.3 Never switchable (always on, whatever the settings say)

1. A chassis number or motor number is **unique** across all vehicles ever recorded (normalised the same way as today). A second vehicle with the same number is never created.
2. A **registered (USED) chassis** is never picked, claimed or released again.
3. A **frozen** chassis stays frozen until an officer unfreezes it, even if the freeze switches are turned off later. Turning a switch off stops new freezes; it does not lift old ones.
4. A **rejected or disapproved** chassis is never selectable.
5. A chassis **reserved** by another open application is not selectable by a second one.
6. The audit log of every chassis action.

Say this in the settings page too, under the switches: "এগুলো সবসময় চালু থাকে" (these are always on), with the list.

### 3.4 With no protection ticked

- **Citizen wizard and counter wizard:** the chassis step asks for the chassis number only. The system looks it up in the master:
  - **found, approved, available** → it is picked and its data fills the vehicle, as today;
  - **found but reserved, used, frozen, rejected or disapproved** → refused with the same neutral message as today ("এই চেসিস নম্বর দিয়ে আবেদন করা যাচ্ছে না" — this chassis number cannot be used for an application). The citizen is never told why or who holds it; the counter operator, who is staff, sees the reason;
  - **not found** → refused ("এই চেসিস নম্বর সিস্টেমে নেই" — this chassis number is not in the system), unless `CHASSIS_ALLOW_UNKNOWN` is ticked (§3.5).
- Rate-limit the lookup as today (`CHASSIS_LOOKUP_RATE`). With the sale code off, a chassis number is the only key, so the rate limit matters more: keep it, and log every lookup.

### 3.5 Unknown chassis allowed (`CHASSIS_ALLOW_UNKNOWN`)

- The chassis step shows "Chassis not in the system? Enter it yourself" only when the number was not found and the setting is ticked.
- The applicant (or the counter operator) types the chassis number, motor number, manufacturer name (free text, or pick from the list), model name, colour, year of manufacture and seats. Optional: battery serial and capacity.
- The vehicle is saved with `chassis_source = MANUAL` (the existing enum value). The application gets the automatic check **`CHASSIS_NOT_IN_MASTER` = flagged**, stored like the other checks. It never blocks on its own.
- **Uniqueness still applies (§3.3).** A typed number that matches an existing vehicle, or a master chassis that is reserved, used or frozen, is refused exactly as in §3.4. A typed number that matches a free master chassis is not allowed as "manual": the wizard says the number exists and switches to the normal pick.
- **The flag is visible everywhere an officer looks:**
  - the list badges (red "চেসিস সিস্টেমে নেই" — chassis not in the system);
  - the application detail chassis block (reuse `chassis_review.build`, `not_in_master`);
  - the verification and inspection screens;
  - the approval screen;
  - the Form-1 PDF (a small line "চেসিস নম্বর সিস্টেমে নেই — আবেদনকারী নিজে লিখেছেন", chassis not in the system, typed by the applicant).
- **At the final approval step** the approver must answer the existing add-to-master question (`ChassisDecision`): add the chassis to the master under a chosen manufacturer, or reject. Approval is refused until it is answered.
- **The inspector** sees "Chassis not in the system" and must tick that they checked the chassis number on the vehicle against the typed one; a mismatch fails the inspection.
- **Report:** add "Applications with a chassis not in the system" to the reports list (filters: date, zone, manufacturer text, state).
- **Turning the setting off later** does not affect applications already submitted: they keep their flag and go on. New applications can no longer type a chassis.

### 3.6 What everyone sees

- **Settings page:** each switch shows who changed it and when (last version). A yellow banner on the page while any protection is off: "কিছু চেসিস সুরক্ষা বন্ধ আছে" (some chassis protection is off), listing which.
- **Officer dashboard:** the same small banner for users with chassis permissions, linking to the settings.
- **Event and notification:** `chassis.protection_changed` goes to super admins and chassis officers (in-app and e-mail), with the before and after lists.
- **Manufacturer portal:** when quota or components are switched off, the entry form simply stops asking or limiting. Nothing is shown about the policy.
- **Citizen:** sees only the simpler chassis step. Nothing about the policy is shown.

## 4. Not in this sub-phase

- Changing the sale-code format or the freeze thresholds (they stay as they are).
- Building X13 chips.
- Any change to fees.

## 5. Tests (must exist and pass)

**Backend (pytest):**
- **The policy:** every combination of the 8 switches is accepted. A parametrised test runs the citizen claim, the counter pick, manufacturer entry, inspection and approval with: all on; all off; each one off alone; each one on alone.
- **All off:**
  - an approved, free chassis found by number alone is picked;
  - not found → refused;
  - reserved, used, frozen or rejected → refused with the neutral citizen text (identical text and similar timing for "not found" vs "held by someone");
  - staff see the reason.
- **Unknown allowed:**
  - an unknown number → application accepted, `chassis_source = MANUAL`, check `CHASSIS_NOT_IN_MASTER` flagged;
  - a number that exists as a free master chassis → told to pick it;
  - a number of an existing vehicle → refused;
  - approval refused until the add-to-master decision is made;
  - "add" creates the master chassis under the chosen manufacturer and marks it USED at issuance;
  - "reject" rejects the application with a letter as today.
- **Never switchable:**
  - uniqueness;
  - a USED chassis;
  - an old freeze stays after the freeze switches are turned off;
  - a reserved chassis.
- **Duplicate switch off:** the duplicate is flagged, no freeze, no second vehicle.
- **Quota switch off:** entry is allowed beyond the quota; the used count still rises; turning it back on refuses the next entry if full.
- **Settings:**
  - a change is versioned and audited;
  - the "Turn all protection off" button makes one version with every switch off;
  - `chassis.protection_changed` is sent;
  - only users with `settings.chassis.edit` can change them.
- **Policy read once per transaction:** a setting changed during a submit does not mix policies (simulate with a patched read).
- **The grep test** from §3.2.

**Frontend (vitest):**
- the settings group renders, greys dependent settings, shows the banner and the always-on list;
- the citizen and counter chassis step works with sale code on and off, and shows the manual entry only when allowed;
- the flag badge shows in the list, the detail and the approval page.

**E2E (Playwright), at least three:**
- **all-off:** a citizen applies with a chassis number only and an officer approves;
- **unknown-allowed:** a counter application with a typed chassis → flag visible to the verifier, inspector and approver → the approver adds it to the master → issued;
- **settings:** an admin turns all protection off, the banner appears, the admin turns the sale code back on, and a citizen is asked for the code again.

## 6. Verify

```bash
make test-be && make test-fe && make lint && make e2e && make ci
```

## 7. Update docs

- `docs/BUSINESS_RULES.md` §6d-4: a new table "Switches" plus the always-on list; describe the unknown-chassis path.
- `docs/DECISIONS.md`: **ADR-X16** — "Chassis protections are switchable; uniqueness, never-reuse and existing freezes are not."
- `docs/RBAC.md`: the setting permission.
- `MANUALS.md`: the administrator section (how to switch, what it means) and the officer section (what the flag means, the add-to-master decision).
- `STATUS.md`, `TODO.md` (X16 done; follow-ups).
- The Bangla user manual: one paragraph in the administrator section.

## 8. Manual test for the human

1. Sign in as super admin → Master Settings → Chassis. Untick every protection. Check that the yellow banner appears and that the dashboard banner appears for a chassis officer.
2. As a citizen, apply with only a chassis number from the demo master. It is picked.
3. Type a number that is not in the master. It is refused. Tick "Allow chassis numbers that are not in the system". Type it again; the manual fields appear; submit.
4. As the verifier, inspector and approver, see the red flag. As the approver, try to approve without answering the add-to-master question (refused), then choose "add" and approve.
5. Tick the sale code again. A new citizen is asked for the sale code.

Commit: `feat(fleet): switchable chassis protections and unknown-chassis applications`, footer `Refs: X16`.
