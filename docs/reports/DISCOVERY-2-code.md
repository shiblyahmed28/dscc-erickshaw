# DISCOVERY 2 — how the code works, and what can be reused

Date: 2026-11-30. Branch `kilocode`, HEAD `93bfa82`. Companion to `DISCOVERY-1-state.md`.

**Read-only.** No tests ran. No code, config, database or git state was changed, and nothing was committed. This file is the only one created. Afterwards, the SHA-256 of every tracked file, of `DISCOVERY-1-state.md` and of `docs.zip` was unchanged. The database was not queried.

**Method and trust level.**
- Everything is **read from code**. Nothing was reproduced or clicked through.
- **Own work:** A2, C5, D, E, F, G, K.
- **Read-only Explore subagents:** A1 and A3; B; C1–C4; H, I, J and L. I re-read their most consequential claims myself; those are marked **✔**. Unmarked rows in those sections are subagent-reported: re-check one before building on it.
- **[inf]** = inference. **Effort** is a rough judgement for reusing or changing what exists, not an estimate of time.
- Line numbers are at `93bfa82`.

**Path prefixes:** `A/` = `backend/apps/`, `W/` = `backend/apps/workflow/`, `T/` = `backend/templates/pdf/`, `FE/` = `frontend/src/features/`, `F/` = `frontend/src/`.

---

## Read first: security findings

Found while tracing the flows. Read from code, **not tested**. Nothing was fixed.

| # | Finding | Evidence |
| --- | --- | --- |
| S1 ✔ | **A citizen's form step can reveal who holds an NID.** When a "new" person (for example a new driver) is entered with an NID that already exists, the error carries that person's internal id and Bangla name, and the citizen API returns step errors unchanged. Separately, an `"existing"` person id returns name, masked NID and age, with no channel or ownership check. The citizen step view declares no throttle and there is no global default | `W/steps.py:171-176` (`PERSON_EXISTS`), `:237-267` (`_person_summary`, `_person_block`), `:645-668`; `A/citizen/views.py:153-170`; `backend/config/settings/base.py:327` (`DEFAULT_THROTTLE_CLASSES: []`). I found no `limit_req` in `infra/nginx/` |
| S2 ✔ | **The vehicle step accepts any existing vehicle id from a citizen.** The citizen API forwards every step body except `owner`; `mode: "existing"` checks only that the vehicle exists, and returns its chassis and motor numbers. At submit that vehicle is used for the garage link (which closes its current primary link) and driver assignments. It needs the vehicle's UUID (not guessable, but a former owner could know it [inf]). I found no later ownership check in submit, gates, checks or issuance | `A/citizen/services.py:183-192`; `W/steps.py:354-370`; `W/services.py:392-393, 465-494`; `A/fleet/services.py:670-690` |
| S3 ✔ | **A manufacturer's own model is approved automatically.** The portal creates an `ApprovedModel` whose default status is `APPROVED`, with no DSCC step; this path also does not call the licence check, so a maker with an expired licence could add one [inf] | `A/fleet/portal_views.py:201-229`; `A/fleet/submissions.py:100-121` (compare `:207, :309, :493` which call `assert_licence_valid`); `A/fleet/models.py:113-115` |

S1 contradicts the "neutral refusal" intended for citizens. Decide on S1 and S2 before any wider use of the citizen portal.

---

## A. Registration flow

### A1. Where a driver is required

**Only a counter draft requires a driver.** No driver gate, check, issuance step or eligibility rule was found. The owner is never added as driver automatically.

| Place | With no driver | file:line |
| --- | --- | --- |
| Validator ✔ (partly) | Non-online: blocking `DRIVER_REQUIRED`. Online: valid | `W/steps.py:645-700` (rule at `:689-690`); tests assert it: `A/citizen/tests/test_application.py:228-234` |
| Same validator with drivers | Max 2, unique shifts, FULL alone, owner once, minimum age, duplicates; reads only the first 4 entries | `W/steps.py:652` |
| Counter wizard step | No client "required" rule; "No drivers added yet". Owner preselected in the dropdown but must be added by a click. The server error blocks Next | `FE/applications/components/steps/DriversStep.tsx:26,37,119`; `FE/applications/pages/WizardPage.tsx:88-96` |
| Counter review | "—"; submit needs `draft.valid` and signature | `FE/applications/components/steps/ReviewStep.tsx:76,91` |
| Citizen step | Optional; "I will drive it myself" unchecked; no client validation | `FE/citizen/components/CitizenDriversStep.tsx:41` |
| Citizen review; officer detail and task review | "No drivers added"; "—" | `FE/citizen/components/CitizenReview.tsx:87`; `FE/applications/pages/ApplicationDetailPage.tsx:107`; `FE/approvals/pages/TaskReviewPage.tsx:186` |
| API | No separate driver serializer: the raw dict goes to the validator | `W/views.py:162-170`; `A/citizen/views.py:153-167` |
| Submit ✔ | Empty list: nothing happens. **Missing `drivers` key:** an online `{}` validates, then submit indexes `form["drivers"]["drivers"]`, which would raise `KeyError` (500) if the step was never saved [inf]. The UI requires every step saved | `W/steps.py:797-805`; `W/services.py:471`; `W/serializers.py:342-344` |
| Gates, checks, NEW chain | None for drivers (`gates.py:186` is only for the DRIVER_CHANGE service). DB-edited policies not inspected | `W/gates.py:192-205`; `W/checks.py:44-105`; `W/management/commands/seed_policies.py:155-195` |
| Issuance | No driver reference | `W/issuance.py` |
| Form-1 PDF | Schedule I items 1–17 have no driver field, even when drivers exist | `W/form1.py:115-170`; `T/form1.html` |
| Form-4, registration card, plate | No driver reference | `T/fitness_certificate.html`, `T/card.html`, `W/card_print.py` |
| Blue Book | Snapshot `drivers: []`; PDF prints "—" | `A/fleet/bluebook.py:78-85`; `T/blue_book.html:62` |
| Profiles | Empty list handled | `A/fleet/profiles.py:233-284`; `FE/profiles/pages/VehicleProfilePage.tsx:215` |
| Eligibility; reports | Ignored by eligibility. View: LEFT JOIN, count 0, not part of `legally_eligible`; dashboard counts `without_driver` | `A/compliance/eligibility.py:44-57`; `A/reports/migrations/0001_reporting_views.py:38,48-51`; `A/reports/selectors.py:184-185` |
| Notifications | `DRIVERS` audience resolves to nobody | `A/notify/audiences.py:143-145` |

**When drivers are given:** submit creates or reuses the person, ensures a driver profile and assigns from today (`W/services.py:471-494`). With a duplicate chassis or motor there is no vehicle, so no assignment (`:394, :484`). A new online driver needs Bangla name, date of birth and gender (`A/person/serializers.py:199-205`), but the UI has no gender control and **always sends MALE** (`CitizenDriversStep.tsx:133`).

**DRIVER_CHANGE can remove the last driver.** REMOVE only checks that the person is assigned; no remaining-count check, nor on direct end-assignment (`W/service_requests.py:213-220, 501-512`; `A/fleet/views.py:355-366`; `A/fleet/services.py:813`).

**Coupling/risks:** S1 applies to the driver step. Assignments feed the Blue Book, profiles, notifications, reports, driver change and transfer (`W/effects.py:86-88`). The simulation command assumes an owner-driver (`W/management/commands/simulate_application.py:118`).

**Effort: low–medium.** One backend condition, but two UIs, tests, the missing-key path and downstream consumers touch it.

### A2. How a counter application's fees are paid, and why an operator sees no pay option

#### How each fee works

| Fee | Invoice raised | Payee | How staff can pay it today |
| --- | --- | --- | --- |
| FORM ✔ | On the draft (`W/billing.py:66-90`) | DSCC | "New application" dialog sells it: cash with paper receipt number, or pay order (`FE/applications/pages/ApplicationsPage.tsx:65-200`) → `POST /workflow/drafts/{id}/sell/` (`W/views.py:68, 119-139`; `W/forms.py:319-368`). If the sale fails, the dialog withdraws the draft (`ApplicationsPage.tsx:108-116`). Third mode: legacy paper form (`form.mark_legacy_paid`) |
| FITNESS ✔ | When the stage opens (`W/engine.py:380-416`) | **Government treasury** | Counter payment page only (plus mock buttons below) |
| REG_2P / REG_4P ✔ | When the stage opens (same function; due date from `W/regfee.py`) | DSCC | Counter payment page only (plus mock) |

#### Endpoints and permissions ✔

| Endpoint | Permission and rules | file:line |
| --- | --- | --- |
| `POST /finance/payments/counter/` | `payment.record_counter` + payee operator + open counter day | `A/finance/payment_views.py:82, 161-176`; `A/finance/payments.py:536-558` |
| `POST …/payments/pay-order/` | Same (payee check and counter day inside the service) | `payment_views.py:201-220`; `payments.py:605-640` |
| `POST …/payments/bank-deposit/` | `payment.record_counter` + payee operator; stays PENDING | `payment_views.py:178-199` |
| `POST …/payments/{id}/verify/` | `payment.record_counter` **and** `reconciliation.manage` | `payment_views.py:140-158` |
| `POST /finance/invoices/{id}/pay/` (online, by staff) | `payment.record_counter`. **No staff screen calls it** | `payment_views.py:267-295` |
| `POST /finance/invoices/{id}/mock-pay/` | Mock mode only; counter permission + payee, or an inspector for FITNESS | `A/finance/views.py:361, 434-447` |
| Payee permission | DSCC fees need `payment.record_dscc`; treasury fees `payment.record_police` | `A/finance/payees.py:48-73` |
| Which invoices staff see | `page.revenue` scope + payee scope (Police see treasury only) | `A/finance/selectors.py:55-74` |

Screens: `/officer/payments/counter` (`F/apps/officer/routes.tsx:214-219`; `FE/finance/pages/CounterPaymentPage.tsx`); a mock "test pay" button on the Revenue invoice list (`FE/finance/pages/RevenuePage.tsx:91-106`) and on the inspection page (`FE/finance/components/FeePanel.tsx:43-57`).

#### Default role grants ✔ (`A/iam/registry.py:985` on; evaluated from the file, not the database)

| Permission | Roles |
| --- | --- |
| `application.create_counter` | data_entry_operator, **officer**, dscc_admin, super_admin |
| `payment.record_counter` | data_entry_operator, collection_desk, finance_officer, police_operator, police_admin, dscc_admin, super_admin |
| `payment.record_dscc` | data_entry_operator, collection_desk, finance_officer, dscc_admin, super_admin |
| `payment.record_police` | police_operator, police_admin, dscc_admin, super_admin |
| `page.revenue` | the `record_counter` roles + auditor |

#### Why "no pay option" happens

Independent causes. Which one applies depends on the operator's roles and scope, which I did not check in the database.

1. ✔ **The officer's application page has no fee, invoice or pay element at all**, and neither does the task review page. The staff tracker API does return `invoice_id` on an open payment step (`W/tracker.py:39-40`), but the officer UI uses the tracker only for clock, checks and history (`FE/approvals/pages/TaskReviewPage.tsx:139, 211-237`; `FE/applications/pages/ApplicationDetailPage.tsx:193-308`). The **citizen** tracker does show a pay link (`FE/citizen/components/Tracker.tsx:65-68`).
2. ✔ **Counter payment has no menu item.** The only link is on the Payments page (`FE/finance/pages/PaymentsPage.tsx:242-248`; `F/apps/officer/menu.ts` has no entry).
3. ✔ **The `officer` role can start a counter application but not take money:** the form sale returns 403 and the draft is withdrawn.
4. ✔ **The fitness fee belongs to the treasury.** DSCC counter roles lack `payment.record_police`, so the page shows "not yours" with disabled buttons (`CounterPaymentPage.tsx:55, 98-112`).
5. [inf] **A division-scoped police operator may find nothing:** invoice scoping uses vehicle scoping, which handles ALL, OP_ZONE and WARD only (`A/fleet/selectors.py:35-59`), so a `POLICE_DIVISION` grant matches no application invoice.
6. ✔ **The counter search is by invoice number only,** UNPAID only, from 3 characters (`CounterPaymentPage.tsx:48-53`; `A/finance/views.py:386-387`). No search by application number or name; PARTIAL excluded. The Revenue list shows the application number but offers no cash action.
7. A closed counter day refuses cash and pay orders (`A/finance/counter_day.py:70-75`).

A counter applicant can pay later stages online only through the citizen account that is created after submit when `COUNTER_ACCOUNTS_ENABLED` is on and a usable email or mobile exists (`W/services.py:596-607`; `A/iam/services/citizen_accounts.py:276-361`).

**Coupling/risks:** payment rights are the product of three things (permission, payee permission, invoice visibility scope), so a role change can fix one and still fail on another.

**Effort: low–medium.** The endpoints exist; the gaps are screens, navigation, search, role grants and police scoping.

### A3. Garage choice, and manual chassis entry

#### Garage

| Topic | Citizen (online) | Counter |
| --- | --- | --- |
| Listed | APPROVED and active (`A/citizen/selectors.py:60-65`) | PENDING + APPROVED and active; **no status returned**, so PENDING cannot be told apart (`W/views.py:621-648`) |
| Endpoint, permission | `/citizen/garages/approved/`, citizen login (`A/citizen/views.py:887-908`) | `/workflow/wizard/garages/`, `application.create_counter` (`W/views.py:583-585`) |
| Pick a PENDING garage | **No** (`GARAGE_NOT_USABLE`) | **Yes** |
| Server refuses | Anything not APPROVED | CLOSED or SUSPENDED (`W/steps.py:582-601`) |
| Create a new garage inline | **Yes** | **Yes** (`FE/applications/components/steps/ZoneGarageStep.tsx:106-175`; server checks `W/steps.py:602-621`) |

- Creation happens at submit, as **PENDING**, calling the service directly without `garage.manage` or the API's ward-scope check (`W/services.py:443-464`; `A/geo/models.py:194-196`; compare `A/geo/place_views.py:79-110`).
- ✔ `area`, other-area text, address line and owner person are **silently dropped** (`FE/garages/components/PlaceForm.tsx:114-117` vs `W/steps.py:628-642`).
- The citizen UI forces "owner is garage owner" for a new garage; the server trusts the client value in both channels (`ZoneGarageStep.tsx:122`; `W/steps.py:560`).
- Linked only when a vehicle exists; refuses CLOSED/SUSPENDED and, if enabled, over capacity (`A/fleet/services.py:652-669`).
- **Approval:** `POST /geo/garages/{id}/status/` with `garage.manage` (explicit seed grant found: `officer`); no approval task or event (`A/geo/place_views.py:122-136`; `A/geo/place_services.py:236-243`).
- **No APPROVED requirement anywhere at approval or issuance.** A pending garage still decides police division and zone source, and goes on the Blue Book (`A/police/services.py:112-120`; `W/zones.py:23-28`; `W/issuance.py`). No re-check if it is later suspended.
- A verification officer can swap to another APPROVED garage during DSCC verification (`application.change_garage`, `W/garage_change.py:30-75`); this does not approve the pending one.

**Coupling/risks:** garage ward drives zone, quota and police routing; `get_garage` ignores `is_active` (`A/geo/selectors.py:200-201`).
**Effort: medium.** Status rules are spread over lookup, validation, assignment and officer change.

#### Manual chassis entry (R3.2)

- **Allowed in both channels, with no precondition** (`FE/applications/components/steps/ChassisPicker.tsx:85`). NEW needs an approved model; REGULARISE does not (`W/steps.py:396-397`).
- If either number is in the chassis master **in any status**, `CHASSIS_IN_MASTER` blocks (`W/steps.py:408-413`). Search lists only DSCC-approved records, so an unapproved one can be neither picked nor typed (`A/fleet/chassis_services.py:528-548`).

| Marking | file:line |
| --- | --- |
| Flag `CHASSIS_NOT_IN_MASTER` | `W/enums.py:328`; set `W/steps.py:414` |
| `chassis_source = MANUAL` | `A/fleet/enums.py:108-110`; `W/services.py:429-440` |
| `fields_edited_from_master` (master picks only, when editing is enabled; numbers not editable) | `W/steps.py:490-513`; `A/fleet/chassis_services.py:639`; `A/fleet/services.py:471-524`. No flag or gate for edits |

- **Approver decision** `ADD_TO_MASTER` / `KEEP_MANUAL` is required at the final step of NEW/REGULARISE for an unlinked manual vehicle (`CHASSIS_DECISION_REQUIRED`); add needs a manufacturer, keep needs a reason (`W/approvals.py:175-189, 227, 260-270`). Adding creates a USED master record; the source stays MANUAL and the flag stays (`A/fleet/chassis_services.py:685-718`). With no active policy, no prompt would appear [inf].
- **It also gates:** the `CHASSIS_FREE` check returns WARN without a master link, which prevents skipping straight to the CRO (`W/checks.py:70-76`; `W/engine.py:620-638`). Inspection comparison has nothing to compare (`W/inspection_context.py:74-107`).
- **Shown in:** wizard badge and review chips (`VehicleStep.tsx:217,244`; `ReviewStep.tsx:121`), application lists and detail (`ApplicationsPage.tsx:382`; `ApplicationDetailPage.tsx:69,244`), `FE/applications/components/ChassisReviewBanner.tsx:15-40`, decision form `FE/approvals/components/DecisionPanel.tsx:72,107`, vehicle profile `VehicleProfilePage.tsx:262-266`. The citizen serializer drops `flags`.
- A duplicate chassis or motor creates **no vehicle** (so no chassis source, banner or garage link), but a new garage is still created (`W/services.py:394`).

**Coupling/risks:** S2 sits in the same validator. Provenance spans wizard, fleet, approval, checks and inspection.
**Effort: medium–high.**

---

## B. Masking, hiding and redaction for staff

Formats: **N1** `•••••• 1234` (`pii.mask_nid`) · **N2** `••••1234` (written inline) · **M1** first 3 + dots + last 4 (`pii.mask_mobile`).

### B1. Masked or redacted

| Place | Field | Rule | file:line |
| --- | --- | --- | --- |
| Helpers | NID, mobile | N1, M1 | `A/core/pii.py:71-86` |
| `contact.mask` | mobile, email | `+88017•••••678`; `r•••@domain` | `A/iam/contact.py:82-87` |
| `MaskedField` | any | Raw with permission, else masked | `A/core/serializers.py:57-73` |
| Person list, detail, similar; driver list | NID, mobile | N1 for all; mobile raw only with `person.view_mobile` | `A/person/serializers.py:61,68-69` |
| Duplicate-person error | NID | N1 | `A/person/services.py:126` |
| 360° profiles | NID, mobile | N1 for all; mobile raw with `view_mobile` | `A/fleet/profiles.py:145-164` |
| Fleet owner; duplicate chassis; wizard lookup; summaries | NID | N1 | `A/fleet/serializers.py:118-119`; `A/fleet/views.py:275`; `W/views.py:753`; `W/steps.py:237-254` |
| Application `form_data` | encrypted NID, hash, `mobile` | Blob and hash always removed; M1 only for keys named `mobile`, unless `view_mobile` or the creator editing a draft | `W/serializers.py:22-35, 288-292` |
| Draft basic details | mobile | Same rule repeated; with stored `+880…` the visible prefix is probably `+88` [inf] | `W/serializers.py:346-356`; `W/forms.py:65` |
| Forms bought outside the system | buyer mobile | M1 **even for `view_mobile` holders** | `W/forms.py:531` |
| Inspection context | NID | N2 | `W/inspection_context.py:134` |
| Global search | NID | N1; no mobile in results; full NID matched by hash only | `W/search.py:45,63-65` |
| Staff profile | own NID | N1; no staff reveal found | `A/iam/profile_serializers.py:99-100` |
| Handover screen, log, audit | owner mobile, email | `contact.mask`, stored as `target_hint` | `W/handover.py:68-72,334` |
| OTP records, signup and lockout audit | contact | `contact.mask` | `A/iam/otp.py:134,208,229`; `A/iam/services/citizen_accounts.py:127` |
| Driver-add service request | driver name | NID mask replaces the name only for non-staff before approval; staff see it | `W/service_view.py:132` |
| Blue Book | NID, mobile | N1, M1, **frozen in the snapshot** | `A/fleet/bluebook.py:18-20`; `T/blue_book.html:51-53` |
| Form-1, receipt, invoice, Mushak-6.3 | NID | N2 | `W/form1.py:87-88,155`; `A/finance/receipts.py:100`; `A/finance/documents.py:99`; `A/finance/mushak.py:318` |
| Public receipt verify | payer name | Initial + dots per word | `A/finance/receipts.py:144-166` |
| CR80 card | address | Clipped at 62 characters | `W/card_print.py:53,58-61,149` |
| OWNERS report | NID | Bare last 4 | `A/reports/datasets.py:109,715` |
| Notification delivery log | `to_address` | Always masked | `A/notify/serializers.py:93-98,125-126` |
| Notification templates | NID, mobile, address | By rule, never in context | `A/notify/catalogue.py:5` |
| Audit writes | keys `nid`, `nid_encrypted`, `nid_hash`, `mobile`, `phone`, `present_address`, `permanent_address`, secrets | `<redacted>` by **exact key** at write time | `backend/config/settings/base.py:211-224`; `A/core/audit.py:117-127`; `A/core/pii.py:33-48` |
| Audit UI | redacted values | "Hidden" | `FE/audit/components/AuditDiff.tsx:5,20` |
| Basic-details audit | name, mobile, email | set / not set only | `W/forms.py:162-163` |
| Duplicate-phone command | phone | `••••` + last 4 | `A/iam/management/commands/check_duplicate_phones.py:33` |
| Raw payment payloads | secret-like keys incl. `msisdn` | `***`; raw sent only with `reconciliation.manage`. Misses `mobile`, `phone`, `email` | `backend/integrations/payments/scrub.py:8-19`; `A/finance/payment_serializers.py:39-43` |
| `MaskedNid` UI ✔ | NID | With `view_full_nid`: **reveals automatically on load**, with hide/show (by design, R2.2 / ADR-R-004) | `FE/person/components/MaskedNid.tsx:15-45` |
| Person edit form | mobile | A value containing `•` is blanked | `FE/person/components/PersonForm.tsx:98` |
| `NidInput` | typed NID | Not masked | `F/shared/components/NidInput.tsx:22-70` |

**`person.view_full_nid`** (`A/iam/registry.py:263-270`): super_admin, dscc_admin, verification_officer, officer, police_viewer, collection_desk, and police_admin (as the union of police roles [inf]). **`person.view_mobile`** (`:287-294`): super_admin, dscc_admin, verification_officer, officer. Live assignments were not checked.

**Reveal** ✔: `POST /person/persons/{id}/reveal-nid/`, permission above, `no-store`. **A reason is optional** (blank is recorded as "profile view"; a given one needs 10 characters). Audit `VIEW_SENSITIVE` without the number (`A/person/views.py:157-170`; `A/person/services.py:574-595`). The UI ignores the returned `expires_in` (no hide timer). No reveal exists for mobile or email.

### B2. Shown unmasked to staff

| Place | Field | Condition | file:line |
| --- | --- | --- | --- |
| **Registration card PDF** ✔ | **full NID**, owner address | `registration.print_card`, not `view_full_nid`; **no NID-view audit** (deliberate: code comment "R-D19") | `W/card_print.py:129-150`; `W/registration_views.py:34, 180-208` |
| The stored card PDF via the generic file route | full NID | Uploader or `page.audit` (includes `auditor`, who lacks `view_full_nid`); needs the file id [inf] | `A/core/files.py:179-206` |
| Uploaded documents incl. NID copies | whatever the image shows | `document.view`, any zone | `A/core/files.py:223-238`; `W/selectors.py:136-175` |
| Person detail | email, all addresses | `page.owners` / `page.drivers` | `A/person/serializers.py:159-184` |
| 360° profiles | present and permanent address | page permissions | `A/fleet/profiles.py:170-171` |
| Save-step response | mobile | Anyone who may save the step | `W/views.py:176` |
| Application `form_data` | email, addresses, last 4 | Only blob, hash and `mobile` are handled [inf] | `W/serializers.py:22-35` |
| Form-1, Mushak, Blue Book | addresses | Whoever opens the PDF | `W/form1.py:152-153`; `A/finance/mushak.py:317`; `A/fleet/bluebook.py:19` |
| SMS outbox (mock only) | full number and text | `notification.log_view` | `A/notify/views.py:171-195` |
| Mock SMS email copy | number, text | Whoever reads that mailbox | `backend/integrations/sms/mock.py:9-22` |
| Delivery log extras | body, raw error; address filter matches unmasked | log viewers | `A/notify/serializers.py:108-123`; `A/notify/views.py:239-240` |
| Audit detail | email, last 4, structured address lines, emergency phone | `audit.view` (keys not in the redaction list) | `A/person/services.py:59,74-91`; `A/iam/services/profiles.py:32,48,57,83`; `W/service_requests.py:72-82,340-344` [inf] |
| Audit list, login events | actor email, IP, user agent | `audit.view` | `A/core/serializers.py:46-48`; `A/iam/serializers.py:447-460` |
| User administration; staff profile | staff email, phones, address | `page.users` / self / manage | `A/iam/serializers.py:309-313`; `A/iam/profile_serializers.py:39-130` |
| Act-as search | citizen email | super admin | `A/iam/act_as_views.py:28-57` |
| Django admin | user email, phone | admin access | `A/iam/admin.py:7-37` |
| Manufacturer master data | phone, email, address | settings UI | `A/fleet/serializers.py:44-49` |
| Event actor names | email as fallback | blank names | `W/serializers.py:135,296` |

The plate, Form-4, letter, defect-notice and driver templates showed no owner NID or contact placeholder. Business addresses of places and offices were not audited exhaustively.

**Coupling/risks:** N2 is copied in five places and reports use a third form; email keeps 1 character in one masker and 2 in another; the `view_mobile` rule is repeated four times with different exceptions; form and audit masking depend on key names; the card, the file route and uploaded documents bypass the permission-and-audit path; exact mobile and last-4 search work without `view_mobile` (`A/person/selectors.py:50-67`); the UI detects masking by the `•` character; stored snapshots and PDFs keep old formats; the `MaskedNid` comment lists default holders that no longer match the seed.

**Effort to change the policy: high.** Central helpers exist, but the policy is spread across inline formats, repeated checks, key-based redaction, PDFs, snapshots, file access and an auto-revealing UI.

---

## C. Reuse for a shared licensing engine

### C1. Workflow engine

| Part | For a type with no vehicle |
| --- | --- |
| Policy and snapshot | Reusable, per (type, zone) (`W/engine.py:182-225`). A new type or kind is a model choice, so a migration [inf] |
| Creating an application | **Not reusable:** forms and citizen drafts allow only NEW/REGULARISE (`W/forms.py:103`; `A/citizen/serializers.py:83`) |
| Request numbers | Reusable with a `NUMBER_PREFIX` entry (else `APP`) (`W/services.py:69-74`; `W/enums.py:225-238`) |
| PAYMENT stage | Fee code must be in the fixed `FeeCode` enum; **a non-billable fee silently skips the step**; invoice kind is FITNESS or APPLICATION (`W/engine.py:327-331, 380-416`; `A/finance/enums.py:7`) |
| TASK stage | Officer tasks generic. Among citizen tasks only `SUBMIT` completes itself (`:516-519`); no caller of `applicant_done` found |
| BOOKING stage | Tied to police divisions (C2) |
| SYSTEM stage | Only `FITNESS_DOCUMENTS` and `ISSUANCE`; unknown actions pass silently (`:549-591`) |
| Return, clarify, resubmit, escalate | Generic (`W/approvals.py:370-498, 550-682`); resubmit falls back to DSCC verification (`:675-676`); citizen upload types fixed (`A/citizen/serializers.py:277-287`) |
| Rejection, appeal | Run without a vehicle; refunds only for `REG_` invoices (`A/finance/refunds.py:221-231`); letters cite SRO Rule 4(6)/(7) and registration wording (`T/rejection_letter.html`, `T/appeal_letter.html`) |
| Decision clock | Starts only when a step reaches `REGISTRATION_FEE_PAID` (`W/engine.py:641-660, 707-708`; `W/clock.py:21-25`) |
| Notifications | Generic context (vehicle may be absent); type labels incomplete (`A/notify/catalogue.py:120-166`; `A/notify/labels.py:4-13`) |
| Citizen tracker | API and component generic (`W/tracker.py:27-85`; `FE/citizen/components/Tracker.tsx:18-70`) |

**State machine:** `ApplicationState` is a fixed enum with e-rickshaw, inspection and plate wording (`W/enums.py:31-150`). `REGISTERED` is reachable only from the two deciding states (`W/transitions.py:26-54`), and ✔ `complete_application` ends in `REGISTERED` by default (`W/engine.py:832-833`); staged policies need a step whose done state is `REGISTERED` (`:914-937`).

**All the couplings found**

| Coupling | file:line |
| --- | --- |
| Type branches: service types, driver licence, fitness renewal | `W/engine.py:709-719, 804-853` |
| Step and fee codes: `FORM` + `FormPurchase`; `REG_BY_SEATS` from chassis seats; `REG_` due date; `SUBMIT`; `COLLECTION`; system actions; simulation names | `W/engine.py:79, 310-326, 370-377, 402-405, 519, 549-598`; `W/billing.py:38-47`; `W/simulation.py:162-177` |
| Auto-skip: only `STRAIGHT_THROUGH_TO_CRO`, needs NID mock pass | `W/engine.py:620-638` |
| Checks: AGE, NID_LIMIT, CHASSIS_FREE, DUPLICATE, NID_MOCK, DOC_QUALITY | `W/checks.py:44-126` |
| Hooks: payment resume generic; form hook issues numbers; reversal acts on `REG_`/`FORM`; `FEE_PAID` prefers `REG_`; deadline cancel is registration fee only | `W/engine.py:419-452`; `W/apps.py:27`; `W/reversals.py:32-52`; `W/billing.py:28-35, 142-155`; `W/regfee.py:37-149` |
| Gates: inspection and countersign need vehicle records; NID, quota, handover, registration and transfer gates are domain-specific; `DOCS_VERIFIED` generic but unlisted types require no documents | `W/gates.py:61-205`; `W/required_documents.py:44-63` |
| Reject with `reject_state=FITNESS_FAILED` skips letter and appeal; re-inspection uses `vehicle_id` | `W/approvals.py:285-301, 685-715` |
| ✔ **Types not in `NOT_A_REGISTRATION` count toward the per-NID limit** (see E). Quota counts exclude only fitness renewal | `W/enums.py:180-186`; `W/limits.py:73-81, 98-99` |
| Effects: only issuing types issue; other effects only for transfer, duplicates, cancel | `W/issuance.py:270-279`; `W/effects.py:33-38, 139-140` |
| No zone: only ALL-scope or police-division assignees are eligible (admins bypass); same for zone notices; zone-scoped lists show only one's own | `W/engine.py:93-107, 149-176`; `A/notify/audiences.py:70-78`; `W/selectors.py:40-46` |
| Officer review payload and screens assume chassis, fitness, NID limit, vehicle, garage, drivers | `W/approval_serializers.py:63, 163-220`; `FE/approvals/pages/TaskReviewPage.tsx:173-228`; `FE/applications/pages/ApplicationDetailPage.tsx:75-116`; `W/service_view.py:16-21` |
| Citizen detail always shows vehicle and zone rows; Form-1 only NEW/REGULARISE; booking panel tied to fitness states | `FE/citizen/pages/ApplicationDetailPage.tsx:97-188` |
| Hard-coded type lists in inbox and policy editor | `FE/approvals/pages/InboxPage.tsx:25`; `PolicyEditorPage.tsx:24-32` |

**The `DRIVER_CARD` precedent** (a non-vehicle type that already exists): own creator that builds a DRAFT and sets submission and SLA dates by hand, skipping form purchase and checks (`A/person/licences.py:136-245`); a staff-only endpoint with no screen; a one-step unstaged policy (`seed_policies.py:94-98`); a special branch in the engine that approves, issues and sets `COLLECTED` (`W/engine.py:818-826`); a limit exclusion. `GARAGE_LICENCE` is only an enum value and label, mapped to the new-registration kind (`W/enums.py:15, 221`); no API choice creates it.

**Coupling/risks:** as-is reuse is not supported: creation, state words, clock trigger, completion and UI are registration-shaped. Reusing a fitness or registration state also shows its citizen text.
**Effort: medium.** Tasks, returns and appeals are generic; the rows above are not.

### C2. Police booking and slots, for DSCC exams and site visits

- A **police division is mandatory** on places and bookings; slots get it through the place; **no purpose or type field**; unique on (place, date, start) (`A/police/models.py:40-132`).
- A booking **requires an Application**, one open per application (`:90-92, 125-131`).
- `DONE` is set only when a vehicle inspection starts (`A/police/services.py:537-553`; `A/compliance/services.py:132-135`).
- Routing uses the garage ward or registration ward; unrouted cannot book; slot division must match (`services.py:112-143, 233-234, 307-309`).
- Opening rules include fitness states and inspections (`:256-277`). Confirm/reschedule finish the first active BOOKING step of any code (`W/engine.py:498-513`).
- Scope is `POLICE_DIVISION` only; assignees are Police-organisation roles with `booking.manage` (`A/police/selectors.py:52-57, 94-125`).
- Permissions `page.police_bookings`, `booking.manage`, `slot.manage`, `division.manage` (`A/iam/registry.py:332-362`); settings owned by Police and global (`A/core/settings_registry.py:498-550`).
- Messages say "rickshaw inspection", "bring the vehicle", "police changed" (`A/notify/defaults.py:58-140`); `booking.*` link to police pages.
- UI: `FE/police/components/BookingPanel.tsx`, `FE/police/pages/`; dashboard counts inspections and certificates.

**Coupling/risks:** DSCC use would sit under police divisions, roles, settings and messages; an exam and a visit cannot be open at once on one application; there is no non-police path to `DONE`.
**Effort: high.** Slot capacity and locking reuse well (`services.py:221-242`); everything around them is police- and inspection-bound.

### C3. Checklists and inspections, for factory, model, garage and driving-exam use

| Aspect | Fact | file:line |
| --- | --- | --- |
| `Checklist` | Globally unique version, dates, reference. **No kind or subject type** | `A/compliance/models.py:33-43` |
| `ChecklistItem` | code, names, criteria, mandatory, order, unit, limit rule | `:46-63` |
| `Inspection` | **Vehicle required**, plus centre, inspector, checklist, kind; PASS/FAIL | `:66-109` |
| `InspectionResult` | pass/fail, measured and limit value, remarks, **one photo** | `:112-126` |
| `FitnessCertificate` | Vehicle required, one per inspection | `:129-172` |
| Scores | **No score, weight, maximum, pass mark or section** | `:33-172` |
| Result | Any failed recorded or mandatory item fails; measured items fail only above a maximum from a regulatory rule; passing also needs three ticks (documents, NID, chassis) | `A/compliance/services.py:269, 361-408` |
| Publishing ✔ | Only one current checklist: publishing **closes all open versions** and requires five Form-4 item codes | `services.py:640-662`; `A/compliance/selectors.py:16-24` |
| Side effects | Locks the vehicle, one open inspection per vehicle, may bill FITNESS, marks booking done, emits `fitness.*`, creates certificate or defect notice; countersign makes Form-4 and refreshes annual cycles | `services.py:86-200, 381-432, 491-558` |
| Kinds, centres | INITIAL, ANNUAL, REINSPECTION, DEFECT_CHECK; DSCC, PARTNER, BUET | `A/compliance/enums.py:5-33` |
| Permissions | `page.fitness` / `inspection.record`; checklist edit needs a **Police** setting permission; countersign | `A/compliance/views.py:28-30, 95-105, 218-225` |
| UI | Police checklist page; inspection page; binary logic mirrored in `lib/evaluate.ts:12-40` | `FE/fitness/` |

**Possible bug ✔ (read, not reproduced):** the result serializer makes `photo_file` a UUID object (`A/compliance/serializers.py:253`), but the service converts only a `str` into a File (`services.py:332-334`). Sending a photo would likely fail on the foreign key, and the uploader check is skipped. The UI sends it (`FE/fitness/pages/InspectionPage.tsx:85`); no test sending a photo was found.

**Coupling/risks:** publishing any other checklist would replace the fitness one and be refused without its five codes.
**Effort: high.** The versioned item/result pattern fits; subject, selection, scoring, side effects and permissions do not.

### C4. Anything like a committee

| Exists | Missing |
| --- | --- |
| Step modes ANY_ONE, ALL, MIN_N; one role per step (`W/enums.py:351-354`; `W/models.py:328-367`) | Committee, membership or named-member list on a step |
| ALL: one named task per eligible user when the step opens; the tasks are the only snapshot (`W/engine.py:132-141, 353-359`) | Chair, deciding or casting vote |
| MIN_N: N unassigned role tasks, distinct deciders counted, duplicates blocked (`:360-362, 736-745`; `W/approvals.py:250-254`) | Majority of M members (MIN_N makes only N seats) |
| One optional comment per task, shown to staff; `assignee_user` set by ALL, escalation or reassignment | Quorum separate from the minimum |
| Parallel steps with the same number could act as fixed seats [inf] (`:264-284`) | Dissent, abstain or minority record; meetings, minutes |
| Tests for ALL and MIN_N (`W/tests/test_engine.py:332,350`) | Policy editor: no user, chair, quorum or stage-field control (`FE/approvals/pages/PolicyEditorPage.tsx:208-299`) |

A subagent search for committee, quorum, dissent, chair and the Bangla word found nothing in code or docs.

**Behaviour that affects multi-member integrity:** one rejection or return cancels the other tasks (`W/approvals.py:282-298, 378-388`); admins can act on any task; ALL counts approved tasks, not distinct people, so after reassignment one person could fill two seats [inf]; a return keeps earlier approvals, which still count for MIN_N and block re-approval [inf]; ✔ **overturning an appeal creates only one task whatever the mode** (`W/appeals.py:256-264`), so ALL could finish on one vote and MIN_N could stall [inf].

**Effort: medium** for "all approve" or "N approve"; **high** for a real committee.

### C5. Existing licence objects (✔ own reading)

| Object | Fields | Rules, jobs, numbering | Gap for a shared engine |
| --- | --- | --- | --- |
| **Manufacturer licence** | `licence_no`, `licence_valid_to`, `status`, `organisation` on the manufacturer row (`A/fleet/models.py:47-87`) | Valid = active + ACTIVE + number + date not passed (`A/fleet/manufacturers.py:26-39`); hourly expiry suspends; notices 30 and 7 days (`:94-175`). Number typed by an admin | **Not a record of its own:** no application, history table, document, PDF, fee or renewal request; overwritten on renewal (audit log only) |
| **Driver licence** | `DriverLicence`: profile, application id, `licence_no`, issue and expiry dates, status, reason, PDF; one ACTIVE per driver (`A/person/models.py:240-275`) | `DL-YYYY-NNNNNN`, validity from a setting, `A/person/licences.py`; PDF `T/driver_licence.html` | No expiry job, renewal, suspend, fee type, QR or screens |
| Driver card; BRTA data | `DriverCard` (versioned, PDF); `brta_licence_no/expiry` on the profile (`:136-210`) | | Separate from the licence |
| **Garage** | Only `charging_licence_no` and `charging_licence_valid_to` (`A/geo/models.py:189-190`) | `GAR-NNNNNN` identifies the garage, not a licence | **No garage licence exists**; expiry dates are read by no job |
| Charging point, parking | `licence_no`, `licence_valid_to` (`:216-244`) | | Same |

| Shared service | Fact |
| --- | --- |
| Numbering | `A/core/numbering.py`: gap-free, locked, one helper per series; a new series is one function |
| PDF engine | `A/core/pdf.py:29-60`: Django template → WeasyPrint with bundled Bangla fonts → stored file. **Fully reusable** |
| Templates | 15 in `backend/templates/pdf/`; none is a generic licence |
| QR tokens | Target types only **VEHICLE** and **OWNER** (`A/fleet/enums.py:58-60`); the model also carries a registration (`A/fleet/models.py:332-365`) |
| Renewal | `AnnualCycle` requires a **registration** and derives periods from it, with fitness cover (`A/compliance/models.py:175-215`; `cycles.py:45-175`). **Cannot renew a non-vehicle licence.** The reminder, claim-once and invoice patterns are a model to follow, not reusable code |

**Coupling/risks:** four different ways of storing "a licence" and three kinds of expiry handling.
**Effort:** PDF and numbering **low**; QR **medium**; renewal and a common licence record **high** (new).

---

## D. Accounts and organisations (✔ own reading)

| Question | Answer | file:line |
| --- | --- | --- |
| Citizen sign-up | Code to email or mobile → verify → Keycloak user with password, marked citizen → Django CITIZEN user. Fields: contact, code, password, names | `A/iam/public_urls.py`; `A/iam/serializers.py:141-148`; `A/iam/services/citizen_accounts.py:55-138` |
| Person link | Afterwards, in the profile step (NID + date of birth) | `A/citizen/services.py:60-96` |
| Can an applicant choose an application kind? | **No** at sign-up. When applying: NEW or REGULARISE only; owner services: OWNER_CHANGE, VEHICLE_CHANGE, DRIVER_CHANGE | `A/citizen/serializers.py:83, 303` |
| Account type | From the Keycloak client: `citizen-portal` → CITIZEN, any other → STAFF; a mismatch is refused. Only the super admin may enter the citizen portal as staff | `A/iam/services/__init__.py:29-43, 60-103` |
| Auto-creation | Citizens on first token; staff only with `KEYCLOAK_AUTOPROVISION_STAFF` | `:91-96, 116-142` |
| Citizen **and** staff? | **Not as one account:** one `user_type`, unique `email`, unique one-to-one `person`, one organisation. A human can hold two accounts only with different emails; only one can be linked to the Person. Citizen mobiles are unique; staff phones are free text. Staff profile NID is stored separately, not linked to Person | `A/iam/models.py:111-168` |
| Counter account | Made after a counter submit from the mobile or email on file; never takes over an existing account | `citizen_accounts.py:276-361` |
| Manufacturer organisation | Created automatically **with the manufacturer** (code `MFR-…`), by whoever may create manufacturers; also added later when an old row gets licence number and date | `A/fleet/services.py:150-200, 223-236`; `A/iam/services/organisations.py:92-115` |
| Manufacturer users | Normal staff users created in that organisation, with Keycloak credentials and a role of kind MANUFACTURER. **The first user is not created with the manufacturer; there is no self-registration** | `A/iam/services/users.py:112-198` |
| Other organisations | Only the super admin creates them; DSCC, POLICE, TREASURY and CITIZEN are single | `organisations.py:30-89` |
| Org admins | Manage only their own organisation; cannot grant permissions they lack | `A/iam/services/_common.py:114-194` |
| Kinds | `OrganisationKind`: DSCC, POLICE, TREASURY, MANUFACTURER, CITIZEN. `RoleKind`: DSCC, POLICE, MANUFACTURER, SYSTEM | `A/iam/enums.py:59-77` |

**What a new organisation kind would touch:** both enums (choice migrations); the SQL function `iam_role_kind_ok` and three triggers, which compare kinds **generically** (role kind = organisation kind, or SYSTEM with DSCC), so a new kind that pairs with a same-named role kind needs no SQL change (`A/iam/migrations/0010_w11_constraints_triggers.py:6-54`); CHECK `iam_user_has_organisation`; `SINGLE` and the manufacturer-only creation path; `create_role`'s allowed kinds (`A/iam/services/roles.py:77-89`); organisation defaults in `A/iam/models.py:184-214, 290`; role kinds in `A/iam/registry.py:976-982`; scope types and `see_all_kinds` (`A/iam/scoping.py:107`); payee scoping; the manufacturer-only rules in file access (`A/core/files.py:192-204`) and the menu (`organisationKind?: 'MANUFACTURER'`, `F/apps/officer/menu.ts:60`).

**Coupling/risks:** the portal is decided by the client, so a new external party must choose between the officer portal (staff account, as manufacturers do) and the citizen portal.
**Effort:** self-registration of an external organisation is **new**; adding a staff-type kind is **medium**; one login serving both citizen and staff is **high**.

---

## E. Per-NID limits (✔ own reading)

| Topic | Fact | file:line |
| --- | --- | --- |
| Rule | `MAX_REG_PER_NID` = `{limit, mode}`, effective-dated, read when the check runs | `A/core/rules.py:82-85`; `A/core/rule_schemas.py:20` |
| Decision count | live registrations + approved-not-issued + other open applications + declared other-city number + inter-city adapter | `W/limits.py:52-86` |
| Issuance view | registrations + declared + inter-city only | `registered_only=True` |
| WARN / BLOCK | `blocks` only in BLOCK; WARN sets a flag and needs an acknowledgement at approval | `limits.py:26-40`; `W/approvals.py:164-174`; gate `W/gates.py:105-111` |
| Called from | wizard owner step, submit (under a person lock), service requests (new owner), checks, approval panel, gates, effects, issuance, nightly owner scan | `W/steps.py:317`; `W/services.py:373`; `W/requests.py:126`; `W/checks.py:59-65`; `W/approval_serializers.py:194`; `W/gates.py:111,160`; `W/effects.py:70`; `W/issuance.py:61`; `limits.py:116-150` |
| The "ownership summary" | **No function named `nid_ownership_summary` exists.** The nearest are `person.selectors.nid_registration_count`, which sums two registered counters (fleet registrations, workflow open applications) + declared + inter-city, and the profile `nid_meter` | `A/person/selectors.py:85-112`; `A/fleet/apps.py:19`; `A/workflow/apps.py:16`; `A/fleet/profiles.py:314-322` |
| Reports | dashboard counts owners over the limit; view column `owner_vehicle_count` | `A/reports/selectors.py:151-172, 289`; `A/reports/migrations/0001_reporting_views.py:51` |
| Inter-city | Mock adapter keyed by NID hash, returns 0 unless a test sets it. `declared_regs_other_cc` has no screen | `backend/integrations/intercc/mock.py` |
| Hashing | HMAC-SHA256 of the normalised NID with a secret pepper; encrypted copy and last 4 stored separately | `A/core/pii.py:149-156` |
| No NID | Limit cannot be checked: skipped | `W/services.py:373`; `limits.py:123-126` |

**Counting defect candidate ✔:** `NOT_A_REGISTRATION` lists only fitness renewal, the three service types and driver card. So an open **TRANSFER** (applicant: the current owner, `W/requests.py:173`), **DUPLICATE_PLATE**, **DUPLICATE_BLUE_BOOK** or **CANCEL** request counts against that person's limit, on top of the registration itself, and so would any new licence type (`W/enums.py:180-186`; `W/limits.py:73-81`; `A/workflow/selectors.py` `open_applications_of`).

**What a new limit (driving licence, garage) needs:** a new rule code with its schema and seed value; a count query for that object (by person; NID-less persons need a decision); the check at submit under a person row lock, in the established lock order; a registered gate; optionally a check, flag, WARN acknowledgement, profile meter, report and nightly scan. Driver licences already have a one-active-per-driver database constraint plus a one-open-request check (`A/person/models.py:263-275`; `licences.py:154-166`). `check_nid` counts vehicles only and is not parameterised by subject.

**Coupling/risks:** every new application type must be added to the exclusion list by hand.
**Effort: medium.**

---

## F. Fees, settings, roles and menu permissions (✔ own reading)

### F1. Adding a fee type (needs a developer and a migration)

1. Add to `FeeCode` (`A/finance/enums.py:7-40`; the field has `choices`, `models.py:81`) and make the migration.
2. If it is a treasury fee, add to `TREASURY_FEES` (`enums.py:120`). This decides the default payee, hence who may record it (`payees.py:38-52`).
3. Add to `FEES` in `A/finance/management/commands/seed_fees.py`: names, amount, reference, effective date, active. Seeding is get-or-create by (code, date); existing rows are not changed. VAT applies to every code except FORM unless edited (`:195-215`).
4. An amount DSCC has not decided: seed 0 and inactive; it then cannot be billed.
5. Billing: `invoices.create_invoice(lines=[(code, qty)])`; **one payee per invoice** (`A/finance/invoices.py:68-120`; `payees.py:55-62`). Choose an `InvoiceKind` (APPLICATION, FITNESS, RENEWAL, REQUEST, MANUAL, FINE; a new kind is another migration). The engine's stage invoices only use FITNESS or APPLICATION (`W/engine.py:408`).
6. Versions and edits come free: effective-dated rows, no overlap, `/settings/fees` (`A/finance/views.py:66-130`).
7. Also: fee-page group labels (`F/locales/*/settings.json`, `fees.groups`), receipt and report labels, refundable list rule `REFUNDABLE_FEE_CODES`, and the fee-count test (17, `A/finance/tests/test_fee_api.py:66`).

### F2. Settings registry

- One `SettingDef` per key; owners **DSCC, POLICE, SYSTEM** (`A/core/settings_registry.py:1-95`). Groups in use: DSCC registration, citizen, licence, plus managed groups (signatory, mushak, number format, card, plate, fleet); Police fitness, countersign, assignment, enforcement; System.
- **New group in an existing owner:** the permission `settings.<owner>.<group>` is derived (`:68-69, 789-793`); add its bn/en name to `_SETTINGS_NAMES` (`A/iam/registry.py:852-869`), a role grant, `seed_permissions` + `seed_roles --add-missing` + `seed_settings`, the locale key `registry.group.<group>` (`FE/settings/components/RegistrySettings.tsx:174-185`; falls back to the raw name), the permission-count test, and add it to `SETTINGS_ANY` so holders of only that permission see the menu (`F/apps/officer/menu.ts:34-43`). That list is kept by hand: ✔ it already omits `settings.police.enforcement`.
- The page then renders the group automatically. **A new owner (fourth tab)** means changing `OWNERS`, the permission exclusions and `TABS` (`FE/settings/pages/SettingsHubPage.tsx:195-240`).
- DSCC admins are excluded from Police and System settings (`registry.py:872-876`).

### F3. Custom roles in the UI

- Create (optionally copying), edit name, rank and active, set permissions, delete (`A/iam/services/roles.py:63-200`; `FE/roles/pages/RoleEditorPage.tsx`).
- Limits: code `^[a-z][a-z0-9_]{2,49}$`; kind = creator's organisation (only the super admin picks; **only the super admin creates manufacturer roles**, which all manufacturers share); no permission the creator lacks; no self-lockout; system roles cannot be deactivated or deleted; `super_admin` permissions locked; a role ever assigned cannot be deleted (`roles.py:77-185`; `_common.py:163-194`).
- **Permissions themselves are code only.** Some behaviour is tied to role codes, not permissions: `dscc_admin` acts on every task (`W/engine.py:149`); policy steps and notification audiences name roles (`seed_policies.py`; `ZONE_ROLE` in `A/notify/defaults.py`). `page.owners` or `page.vehicles` auto-adds QR access for **default** roles only (`registry.py:969-972`).

### F4. Menu to permission

Each menu item names one permission or a list (any one is enough), plus an optional organisation kind; empty groups disappear; this is display only (`F/shared/layout/OfficerLayout.tsx:29-47`). Routes repeat the permission separately with `guarded()` (`F/apps/officer/routes.tsx:134-145`), and the API enforces it again.

**Coupling/risks:** the same rule is written three times (menu, route, API); counts are pinned by tests.
**Effort:** setting **low**; settings group **low**; fee type **low–medium**; role with existing permissions **none** (UI).

---

## G. Navigation (✔ own reading)

**Officer** — `F/apps/officer/menu.ts` (`OFFICER_MENU`, lines 70-405); rendered in `F/shared/layout/OfficerLayout.tsx:48-105`; labels `nav:group.*`, `nav:item.*`.

| Group | Items |
| --- | --- |
| (none) | dashboard, zoneDashboard, map |
| `manufacturer` | chassisReview, modelsPortal*, chassisPortal*, importPortal* (*manufacturer accounts, or super admin) |
| `registration` | applications, approvals, appeals, vehicles, registrations, owners, drivers, garages |
| `revenueField` | revenue, payments, refunds, reconciliation, counterDay, mushak, fitness, policeDashboard, policeMap, policeBookings, policeSlots, policeSetup, policeChecklist, enforcement, reports |
| `administration` | users, roles, geography, offices, chassis, settings, audit, loginEvents |

Not in the menu: counter payment, charging points and parking (reached by tabs from Garages, `FE/garages/pages/PlacesPage.tsx:137-143`), notifications pages.

**Citizen** — no groups. Five fixed tabs in `FE/citizen/components/CitizenNav.tsx`: home, applications, vehicles, dues, profile (a 5-column grid); no permission filtering. Top bar: `F/shared/layout/CitizenLayout.tsx`. Routes: `F/apps/citizen/routes.tsx`.

**Adding a module group (officer):** a new `MenuGroup` in `menu.ts`; `nav:group.<key>` and item keys in `F/locales/{bn,en}/nav.json`; a lazy import and `guarded()` route per page; permissions as in F2; feature folder. No layout change. An item with `ready: false` gets a placeholder page (`routes.tsx:121-132`).
**Adding to the citizen portal:** edit `ITEMS` and the grid column count; a sixth tab breaks the "five tabs fit 360 px" design.

**Coupling/risks:** one flat level only (no nested modules); `revenueField` already holds 15 mixed items.
**Effort:** officer group **low**; module-style or citizen navigation **medium**.

---

## H. Enforcement and fines

| Subject | Registration | Driver profile | `owner_person` = **fine payer** |
| --- | --- | --- | --- |
| VEHICLE | live one, else first, may be none | – | current owner at filing, else registration owner |
| DRIVER | – | set | **the driver** |
| OWNER | – | – | that person (no owner-profile check) |

(`A/enforcement/services.py:119-157` ✔)

- **Invoice** ✔: kind FINE, payer = `owner_person`, `case_id` only, **no registration or application**; amounts overwritten after creation with VAT and tax zeroed (`services.py:183-210`). Payee from the fee row (treasury). No Mushak. Counter recording needs `payment.record_police`.
- **Lifecycle:** manual settle leaves the invoice payable; withdraw cancels unless paid; a part-paid fine would block withdrawal [inf]. Full payment settles the case. ✔ **No reversal hook:** a reversed payment leaves the case SETTLED. No manual-cancel guard [inf].

| Event | Told (EMAIL + IN_APP) |
| --- | --- |
| case filed, settled, forwarded, withdrawn | "OWNER" only. ✔ **For a driver case that is the driver; no vehicle owner is told** (`A/notify/catalogue.py:475-507`) |
| accident.recorded | owner and zone officer; zone CRO in-app. Driver not told unless also owner; a driver-only accident has no owner |

(`A/notify/defaults.py:835-926`.) With no vehicle there is no zone, so only ALL-scope role holders match. A person with no login gets no in-app message. The filing notice has no citizen link.

**Can a citizen see and pay a fine?** **Yes in code**, when the payer is the person linked to the account: dues filter only on `payer_person_id` (`A/finance/selectors.py:77-82` ✔; `A/citizen/views.py:595-622`), and pay and bank-deposit accept any own invoice (`A/citizen/payment_views.py:33-123`; `A/finance/payments.py:133-217`). A driver who owns nothing can too, if they have a linked account; without one they cannot. No payer means nobody sees it; after a transfer it stays with the filing-time payer. The dues page always shows the mock banner (`FE/finance/pages/CitizenDuesPage.tsx:30-32`). **No citizen page shows cases or accidents.**

**On records:** vehicle profile and person serializer carry **counts only** (`A/fleet/profiles.py:289-290`; `A/person/serializers.py:139-155`), and no screen uses them. Owner and driver summaries and the timeline have nothing. Inspection history is a stub (`W/inspection_context.py:161-164` ✔). **The Blue Book has no case, accident or fine data** (`A/fleet/bluebook.py:24-87`). Status history has `case_id`, but the web "suspend" action sends only a reason (`FE/enforcement/api/enforcementApi.ts:88-91`).

**QR resolve** (in fleet, not ops): targets **VEHICLE and OWNER only** (no driver); any signed-in user may call, 60/min; unknown → 404; non-staff get `CITIZEN` with no data; staff without `profile.view_via_qr` → 403; otherwise type, id and profile path. Every attempt logged; no area scope at resolve (the profile applies it) (`A/fleet/qr_urls.py`, `qr_views.py:30-76`).

Default roles: `violation.record` inspector, case_officer, police_admin; `case.manage` case_officer, police_admin; `accident.record` case_officer, officer, police_admin (+ admins).

**Coupling/risks:** `owner_person` means "the driver" for driver cases (payer, audience and counts); registration-less fines fall out of arrears, zone-scoped invoice views and zone revenue (`A/finance/selectors.py:37-39, 70-74`; `A/reports/revenue.py:33-43`).
**Effort: medium.** Payment is generic; subject links, audiences, display and reversal span several apps.

---

## I. Reports

**Dataset registry** — `A/reports/datasets.py`: `_COLUMNS` (`:47-141`, tuples of id, bn, en), `_DATASET_LABELS` (`:143-155`), `SUPPORTED_FILTERS` (`:214-225`), `_BUILDERS` (`:869-881`), `run_definition` (`:883-901`, unsupported filters refused), `can_access_dataset` (`:917-931`). Preview 1,000 rows, export 20,000. F = zone, ward, capacity; S = status.

| Dataset (columns) | Columns | Filters | Permission (any) / scope |
| --- | --- | --- | --- |
| APPLICATIONS (8) | application_no, type, state, zone, applicant_name_bn/en, submitted_at, sla_due_on | F,S | applications view / zone, ward, division |
| PAYMENTS (7) | invoice_no, kind, amount, payee, channel, paid_at, registration_no (success only) | F | revenue / invoice + payee scope |
| INVOICES_DUES (11) | invoice_no, kind, total, paid_total, due, overdue, due_date, payee, status, registration_no, zone | F,S | same |
| FITNESS (6) | cert_no, vehicle_plate, status, issued_on, valid_until, zone | F,S | fitness |
| BOOKINGS (6) | booking_no, vehicle_plate, place, scheduled_on, status, division | F,S | bookings |
| VEHICLES (8) | registration_no, plate_no, zone, ward, capacity, registration_status, legally_eligible, arrears | F,S | vehicles / payee-scoped arrears |
| OWNERS (5) | name_bn, name_en, nid_last4, vehicle_count, zone | F | owners |
| DRIVERS (5) | name_bn, name_en, driver_no, licence_no, licence_status | F,S | drivers |
| CHASSIS (4) | chassis_no, make, model, status | F,S | chassis / maker organisation |
| CASES (6) | case_no, offence_code, subject_type, status, fine_amount, filed_at | F,S | cases / division, zone |
| ACCIDENTS (5) | accident_no, vehicle_plate, accident_date, location, status | F,S | accidents / division, zone |

Also required: `page.dashboard` for builder endpoints, `report.export` for export, `page.reports` for the web route. Saved definitions are own or shared within one organisation.

**Adding a fixed report** (pattern: revenue by payee): query function (`A/reports/revenue.py:125-150`); view, gating inside `get()` (`views.py:279-292`); `urls.py:25-29`; permission and roles only if new; frontend type, API call and page (`FE/reports/`); route and link; `reports.*` locale keys; regenerate API types, tests and docs [inf]. **The fixed pattern has no export.** A new builder dataset also changes `DatasetKind` (likely a migration [inf]).

| Existing revenue report | Columns |
| --- | --- |
| Dashboard revenue (`revenue.py:92-122`) | total, gross, refunded, by_channel, by_fee, by_zone, source |
| Trend (`selectors.py:492-576`) | bucket, value |
| Drill-down (`:671-684`) | invoice_id, invoice_no, kind, paid_total, paid_channel, paid_at, registration_no, application_no |
| By payee (`revenue.py:125-150`) | payee, channel, gross, refunded, net, totals |
| VAT summary (`A/finance/mushak.py:416-482`) | period, documents, base, vat, tax, total, refund_vat (**always 0**, TODO), net_vat, cancelled counts; by period and fee |
| Mushak register CSV/XLSX (`:489-548`) | serial, issued_at, status, invoice_no, payer, zone, fees, base, vat, tax, total, cancel_reason |
| Reconciliation (`A/finance/models.py:497-546`) | batch and line records; CSV import only, no export found |
| Counter day (`A/finance/counter_day.py:24-128`) | totals by payee and channel, cash system/counted, difference, note, status, verifier |
| Builder | PAYMENTS, INVOICES_DUES |

**Coupling/risks:** past days of the trend come from the KPI view ✔, which sums invoice `paid_total` at the last paid date, **nets no refunds and has no payee dimension** (`A/reports/migrations/0003:35-45`; `selectors.py:508-516`), while today uses payments less refunds, payee-scoped. The two can differ, and past days likely ignore the Police treasury-only restriction [inf]. CASES has no payment status or subject identity; fines drop out of zone-scoped finance datasets.
**Effort: low** for a fixed on-screen report; **medium** with export or a new dataset.

---

## J. Notifications

**Channels:** EMAIL, SMS, IN_APP, PUSH. There are 58 events with default rules; **defaults use only EMAIL and IN_APP**.

| Audience | Default channels |
| --- | --- |
| APPLICANT | both (booking.cancelled: in-app) |
| OWNER | both (fitness.countersigned: in-app) |
| NEW_OWNER, EVENT_ORGANISATION, EVENT_REQUESTER, ESCALATION_TARGET | both |
| DRIVERS | in no default rule |
| TASK_ASSIGNEES | in-app (assigned, SLA amber); breached: both |
| DIVISION_STAFF | in-app |
| ZONE_ROLE | mostly in-app; both for CRO on SLA breach and decision warning/overdue, and officer on accidents |
| PERMISSION | both for chassis verify/approve, reconciliation, issuance failure; in-app for appeals, licence events' chassis managers, policy managers, send-cap warning |

(`A/notify/defaults.py`.)

**Adding an event:** (1) `events.emit` in the service (variable codes also in `DYNAMIC_EMITS`); (2) `NAMES` or `INTERNAL` in `event_names.py`; (3) `@event` context builder and variables in `catalogue.py`, optional preview sample; (4) rules and bn/en text in `defaults.py`; (5) `labels.py` only for new enumerated words; (6) a new audience also needs `audiences.resolve`, `enums.AUDIENCES`, `matrix.COLUMN_NAMES`; (7) `seed_templates` (keeps existing rows unless `--reset`; also in `seed_all`); (8) completeness tests (`tests/test_w22.py:93-125`, `test_notify.py:57-70`); (9) no frontend locale per event appears needed [inf]. Subscribers register automatically.

**SMS:** interface `backend/integrations/sms/base.py`; providers mock (default), `bulksmsbd`, `sendmysms` (**the real two are stubs**), chosen by `SMS_PROVIDER` (`config/settings/base.py:262`); used by `A/notify/services.py:204` and OTP (`A/iam/otp.py:93`); sender from a setting; templates are DB rows, and enabling a channel copies the in-app or email text (`matrix.py:99-143`). Fails after 5 attempts; the daily cap covers email only; mobiles are passed unnormalised although the contract expects `+880` (`audiences.py:46,64`).

**Push:** device model and register/remove endpoints exist (`models.py:35-50`; `views.py:286-305`). **No provider; only a hash of the token is stored**, so nothing could be sent; push messages are stored `PENDING_DEVICE` and never sent or resent ✔ (`services.py:40-47, 215-232`).

**Coupling/risks:** one "OWNER" name covers different people; changed defaults do not reach seeded rows without `--reset`, which overwrites admin edits.
**Effort:** event or audience **low**; live SMS **medium**; push **high** (token storage and provider absent).

---

## K. Manufacturers today (✔ own reading)

| Topic | Fact | file:line |
| --- | --- | --- |
| Licence level | **Per manufacturer only** (`licence_no`, `licence_valid_to`). None per model | `A/fleet/models.py:47-87` |
| Allowed seats | `ManufacturerCapacity` rows (2 and/or 4); cannot remove one in use | `:88-106`; `manufacturers.py:56-91` |
| Model | name, seats, `buet_ref` (free text), `approved_on`, `status` APPROVED/WITHDRAWN, sample flag; unique name per maker | `models.py:107-130` |
| Model approval | **None.** Created APPROVED by a DSCC admin (`settings.fleet_masters_manage`) **or by the manufacturer** (S3). Only action afterwards: withdraw with reason. No documents, test report, committee or expiry | `fleet/views.py:103-112`; `portal_views.py:201-229`; `services.py:255-317` |
| Speed fields | On each **chassis** record: `speed_limiter_kmh`, `horn_db`, `speedometer_fitted`, `controller_no`; limiter and horn checked against settings (25 km/h, 40 dB). Nothing on the model | `models.py:524-527`; `submissions.py:127-172, 402` |
| Chassis fields | maker, chassis and motor numbers (+ raw), model **as text** plus optional `approved_model`, year, colour, seats, body type, length/width/height, status, blocked reason, reservation, used-by vehicle, import batch, remarks, batch, approval status, review note, verified/decided by and at, controller, limiter, horn, speedometer, sold-to NID hash, claim code hash | `models.py:470-530` |
| Chassis review | Two steps on the rows themselves (verify, approve), outside the workflow engine | `submissions.py` |
| Licence gate | Adding chassis and submitting call the licence check; adding a model does not | `submissions.py:207, 309, 493` |
| **Quota** | **Nothing for manufacturers or models** (no production or sales limit). The only quota is per operating zone | `A/geo/models.py:48-49`; `W/limits.py:89-113` |

**Coupling/risks:** "approved model" currently proves only that someone entered it.
**Effort:** model approval workflow, model licence and quotas are **new**; extra model fields **low**.

---

## L. Multi-city readiness

**Count method:** matching **lines** for `DSCC|dscc|Dscc|Dhaka|DHAKA|dhaka|ঢাকা|ডিএসসিসি|DNCC|ডিএনসিসি`, comments included.

| Area | Lines / files |
| --- | --- |
| Backend Python, without tests, migrations, seeds ✔ (re-run, same result) | **436 / 127** (15 are `Asia/Dhaka`) |
| Migrations | 74 / 21 |
| Seed code | 74 / 10 |
| Fixtures | 10 lines |
| PDF and email templates | 21 / 12 |
| Frontend locales | 97 / 27 |
| Frontend source (no tests or locales; generated types add 53) | 112 / 54 |
| infra (no env files) | 73 / 19 (Keycloak realm 32, script 10) |
| Compose; Makefile; nidmock | dev 34, prod 29; 5; 4 |

Largest files: `settings_registry.py` 69, `iam/registry.py` 26, `settings/base.py` 18, `core/messages.py` 15, `finance/mushak.py` 15.

**(a) Display and branding:** invoice, receipt, Blue Book, card, Form-1, driver card and licence, fitness, appeal, rejection, defect and email templates; `T/card.html:40` also hard-codes the head-office address; website and office constants `A/fleet/documents.py:23,26`; OTP text, messages, notification defaults, report definitions, email settings; payee, organisation and signatory default names (some in migrations); `F/locales/*/common.json:3,17`.

**(b) Logic keyed on DSCC — the ones that matter**

| Logic | file:line |
| --- | --- |
| ✔ Mushak serial mark, sequence key, supplier source compare `== "DSCC"` | `A/finance/mushak.py:127, 133, 139` |
| Payee decides which recording permission applies | `A/finance/payees.py:38-52`; `enums.py:112-120` |
| ✔ `organisation_kind_of == / != "DSCC"` | `A/reports/views.py:268`; `A/iam/admin_views.py:477` |
| DSCC sees all organisations' rows | `A/iam/scoping.py:107` |
| SYSTEM roles need the DSCC kind (code and SQL); singleton code = kind; staff default; role kind default | `A/iam/models.py:184-214, 290`; `iam/migrations/0010:7`; `services/organisations.py:30-37`; `services/roles.py:81-85`; `registry.py:980` |
| Super admin lives in DSCC | `A/iam/super_admin.py:70-71` |
| Role code `dscc_admin` | `iam/services/_common.py:28`; `W/engine.py:149`; `iam/registry.py:996`; `seed_roles.py:12, 71-73`; `seed_admins.py:30` |
| Setting owner, stage organisation, centre kind | `core/models.py:107,126`; `settings_store.py:63`; `W/models.py:341,376`; `W/engine.py:930,941`; `compliance/models.py:21`; `menu.ts:37-39` |
| ✔ Number prefixes `DSCC-ER`, `DSCC-DRV` and their recognition in search | `A/core/numbering.py:59,67`; `A/fleet/selectors.py:147`; `W/search.py:75` |
| Stored or API identifiers: `DSCC_BIN`, plate template `DSCC`, `UNDER_DSCC_VERIFICATION`, `DSCC_MAP_TRACED`, `OUTSIDE_DSCC`, `permanent_is_outside_dscc`, theme `DSCC` | various |
| Frontend branding and tabs keyed on DSCC | `F/shared/layout/OrgBrand.tsx:18`; `SettingsHubPage.tsx:207, 232`; `FE/iam/types.ts:26` |

**Numbers and geography:** the plate city prefix is configurable (default Dhaka South, `A/fleet/numbering_format.py:39-41`), the two `DSCC-` prefixes are not. Map bounding box is an env setting (`base.py:207-209`; `geo/geometry.py:97-103`); map centre is hard-coded (`F/shared/map/BaseMap.tsx:8`; `PlaceForm.tsx:170,178`; `geo/tracing.py:169`, `preview.py:100`). **75 wards** is a **database constraint** ✔ (`geo/migrations/0001_initial.py:152`) and is assumed in `geo/models.py:29,100`, `geography.py:30-39`, `area_services.py:344-345,529`, tracing and seeding. **4 colour zones** are assumed in tracing and seeds, with no range constraint found (search not exhaustive).

**(c) Mostly deployment identifiers** (not free to rename on a live install [inf]): Keycloak realm `dscc`, audience, flows, theme, mobile redirect; storage bucket, database and user names, Celery app, Compose names, browser storage keys, CSS classes, `dscc.local` addresses. `Asia/Dhaka` is a time zone, not branding.

**Coupling/risks:** "DSCC" is at once the brand, organisation kind and code, system-owner organisation, payee code, setting owner and role namespace.
**Effort:** **low–medium** for a separate per-city deployment relabelled through text and configuration (with the same geography shape); **high** for different ward or zone structures, or one install serving several cities.

---

## Summary

| Area | Reusable as-is | Needs change | Must be new |
| --- | --- | --- | --- |
| A1 Driver in registration | Driver assignment, driver change | Counter-only requirement; missing-key path; fixed gender; last-driver removal | – |
| A2 Counter fee payment | Counter, pay order, bank slip, verify, receipts, counter day | Role grants, police scoping, invoice search, menu | Pay action on officer application screens |
| A3 Garage; manual chassis | Pickers, manual entry, approver decision | Pending-garage rules, dropped fields, ownership check (S2) | Garage approval flow, if wanted |
| B Masking | Mask helpers, reveal + audit, audit redaction | One policy across formats, card, file route, citizen leak (S1) | Mobile/email reveal, if wanted |
| C1 Workflow engine | Policies, officer tasks, returns, appeals, numbers, tracker API | State words, clock, completion, fee codes, review and detail screens, eligibility without zone | Creator and approved effect per new type; neutral states if wanted |
| C2 Booking and slots | Slot capacity and locking | Routing, permissions, text, completion | Purpose-neutral booking for DSCC |
| C3 Checklists | Versioned item/result pattern, photos (after the likely bug) | Subject, one-current-checklist rule, permissions | Scores, weights, pass mark, multiple checklist types |
| C4 Committee | ALL / MIN_N approval | Appeal reopening, seat counting | Membership, chair, vote, quorum, dissent, minutes, UI |
| C5 Licence objects | PDF engine, numbering | QR targets, driver licence lifecycle | Common licence record, non-vehicle renewal, garage licence |
| D Accounts and organisations | Sign-up, OTP, org-scoped admin, generic role triggers | Kind lists and DSCC defaults for a new kind | External organisation self-registration; dual citizen/staff identity |
| E Per-NID limits | Rule with WARN/BLOCK, hashing, lock pattern | Exclusion list (transfer, duplicates, cancel) | A count and gate per new limit; real inter-city adapter |
| F Fees, settings, roles | Versioned fees, settings registry, custom roles | Code, migration and seeds per fee or permission | – |
| G Navigation | Officer groups and permission filtering | Crowded groups; citizen five-tab limit | Nested modules or citizen grouping |
| H Enforcement and fines | Fine invoicing and citizen payment | Driver vs owner audience, registration link, reversal, record display | Citizen case view, screens |
| I Reports | Dataset registry, scoping, export | Revenue trend consistency, refund VAT | Each new fixed report or dataset |
| J Notifications | Catalogue, matrix, email, in-app | Defaults roll-out | Live SMS provider; push provider and token storage |
| K Manufacturers | Licence gate, chassis batches and review | Self-approved models (S3) | Model approval or licence, quotas |
| L Multi-city | Configurable plate prefix, map box, organisation branding fields | Text, templates, DSCC-keyed logic, prefixes, map centre | Tenancy; configurable ward and zone structure |
