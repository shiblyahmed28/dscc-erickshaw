# X11 — Final review

Started 2026-12-24 at `dae8271`. This file is the resume point. Left out by the human (2026-12-24): X15, RD1 and RD2 (ride app). The live SMS check was done by the human, and the mobile app is back on the list (both 2026-12-25).

**Status words:** OPEN (to fix here) · DECIDE (the human) · FIXED (commit) · DEFERRED (decision, date) · CLOSED (already done or no longer true).
**Evidence:** "code" = read in today's code on 2026-12-24; "lead" = from an older report, still to be confirmed before any fix.

| Block | State |
| --- | --- |
| F0 Inventory | done; decisions settled |
| F1 Test health · F2 Security and money · F3 Workflows · F4 X0–X5 · F5 X6–X10, H1 · F6 Close | **done 2026-12-25**, tag `final-reviewed`; the review of X16 and X17 followed the same day (I-09); the one-worker run is skipped (D-04) |

## Inventory

### To fix (no decision needed)

| Id | Item | Area | Severity | Evidence | Block | State |
| --- | --- | --- | --- | --- | --- | --- |
| I-01 | A citizen's chassis claim is not tied to the sale and never expires: it stays good after the sale code is replaced or the chassis is sold to somebody else | fleet, citizen | medium, security | code: `chassis_services.claim_token`, `claim_valid` | F2 | FIXED (`d157f5d`) |
| I-02 | A driver change locks the vehicle before the person, against the lock order (rule 16): possible deadlock with issuance | workflow, fleet | medium | code: `service_requests._apply_driver_change`, `fleet.services.assign_driver` | F2 | FIXED (`d157f5d`) |
| I-03 | A NID or vehicle that becomes known between the step check and the submit may answer a citizen with that record's data | workflow | medium, privacy | lead | F2 | FIXED (`d157f5d`) |
| I-04 | A tag key file that other users can read only logs a warning, also in production | tags | medium, security | code: `tags/keys.py` | F2 | FIXED (`d157f5d`) |
| I-05 | Inspection actions are scoped by the page right, not by the right for the action | compliance | low | code: `compliance/selectors.scope_inspections` | F2 | FIXED (`d157f5d`) |
| I-06 | Adding any person or vehicle by id to an accident from outside the officer's area | enforcement | low | lead | F2 | FIXED (`d157f5d`) |
| I-07 | A refused account change still uses up one of the officer's daily changes; some audit rows are written after the Keycloak call | citizen | low | code: `account_admin._spend_change` | F2 | FIXED (`d157f5d`) |
| I-08 | The company set-up e-mail goes out before the licence issue is committed | manufacturing | low | lead | F2 | FIXED (`d157f5d`) |
| I-09 | Independent review of X16 and X17 owed | fleet, workflow | — | X16 has an audit, X17 has none | F2 | DONE 2026-12-25: 10 findings fixed ([report](review-X16-X17.md)) |
| I-10 | Limits fixed in code against rule 21: shortest rejection reason (20), shortest sale code (6), export kept 24 h | core | low | code | F4 | FIXED (`d157f5d`) |
| I-11 | The driving exam is checked against today, not the slot's day: it can be booked for a day after the learner permit ends | driving | medium | code: `driving/exam.book` | F5 | FIXED (`d157f5d`) |
| I-12 | A charging point's operator is filled with the electricity provider | garage | low, wrong data | code: `garage/issue.py` | F5 | FIXED (`d157f5d`) |
| I-13 | The browser suite retries a failed test once, which can hide a flaky one | tests | medium | code: `playwright.config.ts` | F1 | FIXED (`d157f5d`) |
| I-14 | Frontend unit tests time out at 5 s in a loaded full run | tests | medium | seen 2026-12-24, three runs | F1 | FIXED (`d157f5d`) |
| I-15 | `make nidmock-test` is not part of `make ci` | tests | low | code: `Makefile` | F1 | FIXED (`d157f5d`) |
| I-16 | Known flakes: a random foreign key in `test_x132_chip`, fixed 999 NIDs that can collide, the reader rate test | tests | low | lead | F1 | FIXED (`d157f5d`) |
| I-17 | Unused Keycloak flow `dscc-citizen-email-otp` in the realm file | infra | low | code | F6 | CLOSED: kept on purpose, no client uses it (`configure.sh`) |
| I-18 | `smoke-p0.1.sh` expects `/` to lead to the officer portal; it is the homepage now | infra | low | code | F6 | FIXED (`d157f5d`) |
| I-19 | `DEPLOY.md` has two sections 20; the boot unit names another folder than the server uses; other guide gaps of the X10.6 audit | docs, infra | low | code | F6 | FIXED (this block) |
| I-20 | `docs/RBAC.md` still names the retired role `verification_officer` | docs | low | code | F6 | FIXED (this block) |

### Needs the human

| Id | Question | Recommended | State |
| --- | --- | --- | --- |
| D-01 | The vehicle page can link a garage of another zone without moving the operating zone (Rule 9(2)) | refuse it | LEFT AS IT IS (the human, 2026-12-24) |
| D-02 | The same offence filed twice for one vehicle and one incident is billed as a repeat offence | warn, and let the officer confirm | DONE: warn and confirm (the human, 2026-12-24) |
| D-03 | Features and design gaps never built (list below) | defer them all | DEFERRED, all (the human, 2026-12-24) |
| D-04 | The backend suite on one worker takes about 6 hours and blocks other test runs | run it overnight, last | LAST, OVERNIGHT (the human, 2026-12-24); **SKIPPED** (the human, 2026-12-25): order-independence stays unproven |
| D-05 | Staff have no screen to book an inspection for a counter applicant without a phone (found in the walk) | the applicant uses the portal account made at the counter | DEFERRED (a new feature, as D-03) |

**D-03 covers:** zone-limited officers for licence applications; a citizen Renew screen; map pin and ward pickers; a screen for a driver change that adds a new person; the driver card QR following the current vehicle; a screen for registrations declared in another city; inspection history on profiles; garage photos and occupancy on the list; portal transfer seen by the seller; handover of a duplicate plate; retry of a rejection letter; report grouping, paging and filters; the design gaps of the City File and Path looks; e-mail and SMS for more tag alarms; plate-desk browser spec; full Bangla manuals; the demo data gaps.

### Waiting for DSCC, a provider, a server or hardware

Kept in `TODO.md` §2 and §4: geography, quotas, fees, refund policy, payment, SMS and NID providers, chips and readers, deployment, hand checks.

### Closed: checked, no longer true

| Item | Why |
| --- | --- |
| Garage capacity race | the garage row is locked before the count (`assign_garage`) |
| No mobile in the officer's applicant block for a driving application | the form's number is used |
| The counter set-password link cannot be sent again | staff can send it from the citizen's account page |
| Double cash entry at the counter without a retry key | the invoice is taken only at its exact open balance |
| Police dashboard without accidents | shown |
| `ApplicationPage` title, homepage date and helpline, city adapter switches | fixed earlier |

The low findings of older reviews that are neither above nor in D-03 are design choices or were not re-checked. They stay listed in `docs/archive/TODO-until-2026-12-24.md` and are looked at in F4 and F5.

## Found while walking the workflows in Chrome (2026-12-24)

| Item | Found | Result |
| --- | --- | --- |
| I-21 | Homepage, Path and City File looks: card titles, the help banner and links light on light | FIXED (`poth.css`, `nothi.css`); `homepage-style.spec.ts` measures the contrast of every text |
| I-22 | Homepage scripts and styles were cached for 7 days without a version in the name, so an upgrade showed old styles | FIXED (`no-cache` + ETag, dev and production nginx); `homepage.spec.ts` |
| I-23 | Sign-up, set-password and forgot-password in a browser that still holds somebody else's session signed the visitor in as that other person | FIXED (`CallbackPage`, `SignedOutPage`, `account` in the three answers); `otherSession.test.tsx`, `auth-citizen.spec.ts` |
| I-24 | Several token renewals at once used one refresh token twice; Keycloak ended the session and an unsaved form was lost | FIXED (`sharedRenewal.ts`); `sharedRenewal.test.ts` |
| I-25 | Lists showed only the first 25 rows with no way to the rest: manufacturer's chassis (so chassis 26 and later could not be sold) and import batches, payments, refunds, reconciliations, cases, appeals, police bookings | FIXED (`Pager`, search by number on the chassis list); `manufacturerPortal.test.tsx`, `enforcement.test.tsx` |
| I-26 | Online applicant told to scan "papers given at the counter"; document count in English digits on the Bangla review page | FIXED (`DocumentsStep`, `CitizenReview`) |
| I-27 | After the citizen asked for an inspection time, the page, the list and the officer's "who is waited for" still said "book a time" | FIXED (`next_actions.py`: waiting for the police; the citizen's pages refresh after booking); `test_booking.py` |
| I-28 | Second sweep of I-25: countersign queue, certificate list, chassis review queue, notification log and "waiting to issue" stopped at 25 rows; the signatory settings offered only the first page of staff | FIXED (`Pager`, `usePageGuard` for a page emptied by a decision, `useActiveStaff`); `fitness.test.tsx`, `chassisReview.test.tsx`, `signatoryPage.test.tsx`, `usePageGuard.test.tsx` |
| I-29 | A citizen whose inspection had begun was still told "come on the booked day" | FIXED (`next_actions.py`); `test_w6_audit.py` |
| I-30 | While the server restarts the Bangla screen showed the proxy's "Bad Gateway" | FIXED (`useApiError`, message in both languages); `useApiError.test.tsx` |
| I-31 | An officer's question stops the clock, but the citizen's home page said "nothing is waiting for you" and the officer's page said it was waiting for DSCC | FIXED (`next_actions.py`: `ANSWER_QUESTION`); `test_clarification.py` |
| I-32 | No officer screen showed the applicant's answer or its files, and no screen let the counter record the answer of an applicant without an online account (the clock stayed stopped) | FIXED (`QuestionsPanel` on the task page in all three styles and on the application page); `questions.test.tsx`, `test_clarification.py` |
| I-33 | "All conditions met: can be printed" although no signatory was chosen (or the QR was revoked): the print was then refused | FIXED (`plate_print.status` names both); `test_plate_print.py` |
| I-34 | Warnings that no longer hold stayed on the application: no fitness certificate, NID not verified, citizen link not verified | FIXED (`workflow/flags.py`, `transitions.set_state`); `test_clarification.py`. Applications settled before this change keep the old warning |
| I-35 | The upload box of a staff signature or photo offered PDF, WebP and 5 MB, which the server refuses | FIXED (`validation.ts` limits per purpose, `FileUpload.tsx`); `validation.test.ts` |
| I-36 | Right after a successful first print the panel said "the print fee is not paid yet", as if something were owed | FIXED (the text now says a second print needs the fee) |
| I-37 | A finished application still said "decision expected by …" in the citizen's list and detail | FIXED (citizen serializers); `test_x94_next_action.py` |
| I-38 | The citizen home said nothing was waiting while a traffic fine or yearly renewal was unpaid | FIXED (`OpenBills` on the to-do card, all three styles); `citizen.test.tsx` |
| I-39 | Bangla messages wrote record numbers in Bangla digits (CASE-২০২৬-…), so they could not be copied into a search | FIXED (`messages.message_pair` keeps numbers that carry Latin letters); `test_messages.py` |
| I-40 | An owner who added a driver to a shift already taken on their own vehicle, or while a driver change was open, read only the neutral refusal | FIXED (the vehicle's own state is checked before the NID lookup, same answer for any NID); `test_x11_review_services.py` |
| I-41 | A super admin acting for a citizen could not choose a blood group or read the garage form's options: the "act as" header was honoured on `/citizen/` only | FIXED (`iam.authentication.CITIZEN_APIS`: also the driving, garage and assistant citizen endpoints); `test_super_admin.py` |
| I-42 | The report "Applications with a chassis not in the system" showed raw text keys as headings | FIXED (texts added; the server now sends its own label for every column and total as a fallback); `x81FixedReports.test.tsx`, `test_x81_reports.py` |
| I-43 | At the learner permit fee the citizen read "Approved: the licence will be issued after the fee" before anybody had checked the application; the officer's button for a photo said "Open PDF" | FIXED (own text for the driving fees; "Open file"); `licenceApps.test.tsx` |
| I-44 | The exam booking list did not name the centre, so slots at one time looked the same; times and counts were in English digits on a Bangla page | FIXED; `drivingExam.test.tsx` |
| I-45 | The charging form called the meter number, the supplier, the Government approval number and the number of extinguishers optional, but the submit refused without them | FIXED (the server asks for the meter and the supplier only with a legal connection, and the label follows the tick); `test_x71_garage_application.py`, `garage.test.tsx` |
| I-46 | A counter clerk typed the buyer's name and mobile twice: at the sale of the form and again in the owner step | FIXED (the owner step starts with them); `PersonEntry.test.tsx` |
| I-47 | The vehicle step showed "Seats (with driver)" beside the passenger capacity with the same number; the driver is not counted since W4.1 | FIXED (one row, the passenger capacity); `chassisSelection.test.tsx`; two old lines in `BUSINESS_RULES.md` marked as replaced |
| I-48 | The garage picker of the counter showed the raw word "APPROVED" | FIXED; `ZoneGarageStep.test.tsx` |
| I-49 | The counter's document step marked a "registration fee receipt" as required; that fee is due only after the inspection, and the server never asked for it | FIXED (the form fee's receipt, optional; the review shows the number recorded at the sale); `DocumentsStep.test.tsx` |
| I-50 | The counter's confirmation, its printed slip and the citizen's timeline gave a decision date counted from the submit; the 30 working days start with the registration fee. The confirmation also said "waiting for review" when the fitness fee is due, and wrote the number in Bangla digits | FIXED (new registrations say from when the time is counted); `test_application.py`, `submitted.test.tsx` |
| I-51 | After taking a fee at the counter, the application still said "fee due" until the page was reloaded | FIXED (every payment action refreshes the application, its tasks, the licence application and the case); `finance/api/refresh.test.ts` |
| I-52 | The battery the applicant declares was saved and printed on Form-1, but the inspector never saw it, although the form promises the comparison: a wrong battery number passed unnoticed | FIXED (two rows, serial and capacity, marked when they differ); `compliance/tests/test_w62.py` |
| I-53 | The registration review still offered "Verify" on a paper already verified (the licence review does not) | FIXED; `reviewPanels.test.tsx` |
| I-54 | An applicant without a structured address could pick any zone, but the plate is issued in the garage's zone (`ZONE_SOURCE` = garage), so the wrong zone's officers and quota were used until the issue (APP-2026-001087: asked Z2, plate Z1) | FIXED: the garage's zone is taken as soon as the garage is picked, and the step says so; `test_registration_area.py`. An applicant with a structured address keeps the address's zone for the review (decision R-D3) |
| I-55 | The approval text message said "Pay in the portal" although every fee is paid before the approval | FIXED (`sms_texts.py`; migration `notify.0009` corrects the stored text unless an administrator edited it); `test_x82_event_sms.py` |
| I-56 | The officer list and detail showed the estimate made at the submit as the decision deadline, also after the legal clock had started | FIXED (`dueOn` in `applications/states.ts`); `submitted.test.tsx` |
| I-57 | After a visit was booked, a checklist signed or a committee decision made, the application's status on the officer's page stayed old until a reload | FIXED (`licenceApps/api/refresh.ts`, used by appointments, checklists, committee rounds, the driving exam); `refresh.test.ts` |
| I-58 | The committee's page called every paper a "PDF", also a picture | FIXED ("Open the file") |
| I-59 | The quota request did not say whether the number is extra vehicles or the new total (it is added); the company banner showed the seats in English digits | FIXED (label in both languages, Bangla digits); `manufacturer.spec.ts` |
| I-60 | The chassis list showed a frozen chassis as "available" | FIXED (chip "Frozen" in the list and on the page); `chassis.test.tsx` |
| I-61 | While a super admin acted as a citizen, the home page offered "add your mobile number": it would have changed the **admin's own** account; the greeting named the admin, and a mobile-only account was listed by its made-up e-mail address | FIXED (card hidden while acting, the citizen's name and mobile shown, all three looks); `accountForms.test.tsx`, `actAs.test.tsx`, `test_super_admin.py` |
| I-62 | The citizen account page showed raw codes (type, state, step, licence, invoice, payment, message) and the history as raw JSON with the sealed NID blob; its tab labels overlapped | FIXED (the words of the other pages, event and step names from the API, named actions with a field-by-field change, the NID opened as on the audit page); `citizenAccounts.test.tsx`, `test_x93_account_admin.py`, `citizen-accounts.spec.ts` |
| I-63 | (a) A confirmation dialog kept a cancelled reason and offered it for the next record (reasons go to the audit log); (b) when the citizen's account could not be read, the home page said "complete your profile" instead of showing an error | FIXED (all dialogs through the shared one; all three looks); `ConfirmDialog.test.tsx`, `citizenStyles.test.tsx` |
| I-64 | The public homepage told citizens the wrong order of the registration steps (DSCC's check before the inspection, the registration fee after the decision, the fitness fee before submitting); the homepage editor listed English titles on a Bangla screen | FIXED in the shipped content and, on the dev site, through the editor (version 18). **An existing site keeps its own text: correct it in the editor**; `test_x108_content.py`, `homepage.test.tsx` |
| I-65 | The assistant's "I did not understand" answer prints an empty "(hotline )" when no hotline is set | FIXED (the fallback and the office answer leave the hotline out, other answers say it is not published yet); `test_engine.py`, `test_intents.py` |
| I-66 | A menu page that lies under another one marked both as the current page (File a case and the list of cases; also payments, reports, settings), in all three looks | FIXED (the longest menu path wins); `shells.test.tsx` |
| I-67 | City File, citizen portal on a phone: the bell lay over the portal's name and the language switch was squeezed | FIXED (the name has its own row, as in Classic); `e2e/style/smoke.spec.ts` |
| I-68 | Browser specs: (a) `citizen-apply` expected a legal deadline before Form-1 is complete (rule of I-50) and `driving-exam` could pick an exam day after the permit ends (rule of I-11); (b) `poth-process` pressed the approve key before the task had loaded and then waited 10 minutes; (c) a stuck click was reported only as a time-out of the whole test | FIXED (new rule expected; a day inside the permit; waits for the task's buttons; 60 s limit per action) |
| I-69 | Phone, Path look: the account button in the top bar was squeezed to 5 px at 360 px | FIXED (`PothOfficerLayout.tsx`, `UserMenu.tsx`); `wizard-phone.spec.ts` |
| I-70 | An application withdrawn before it got a number was an empty link in the lists | FIXED ("No number yet" in all lists and profiles); `ApplicationsPage.test.tsx` |
| I-71 | Browser tests failed or hung now and then without a fault in the system: the browser shared the computer's network, and a container that starts or stops anywhere makes Chrome drop its requests (seen 2026-12-25 16:15:33, `ERR_NETWORK_CHANGED`) | Changed: the browser has its own network (`infra/e2e/forward.mjs`). Tried: 19 tests passed while containers were started and stopped on purpose; earlier hangs probably had the same cause, not proven |
| I-72 | Five browser specs were out of date or too impatient: the first menu wait (5 s), the decision date of I-50, a notice title in the other language, the whole-test limit of the appearance editor | FIXED; 12 tests of the changed specs passed |

### The two full browser runs

| Run | Result |
| --- | --- |
| 2026-12-25 14:49 | 113 passed, 7 failed, 1 skipped: I-72, and one page load that hung (I-71) |
| 2026-12-25 15:36 | 119 passed, 1 failed (I-71), 1 skipped; it does not count |
| 2026-12-25 16:26 | **120 passed**, 1 skipped, on the tests' own network |
| 2026-12-25 17:23 | 119 passed, 1 failed, 1 skipped: the sideways-scroll test reached its own 15-minute limit (8.6 minutes in the run before) while another project's tests used much of the computer. It is now four tests, one per width, with the same checks |
| 2026-12-25 18:51 | **123 passed**, 1 skipped |
| 2026-12-25 19:39 | **123 passed**, 1 skipped: green twice in a row |

Walked in Chrome: sign-up → profile → form purchase → manufacturer adds, submits, DSCC verifies and approves a chassis → sale code → wrong code refused neutrally, right code accepted → zone, garage, driver, documents → submitted (APP-2026-001086).

### Walk of the F3 workflows in Chrome (2026-12-24/25)

| Workflow | Result |
| --- | --- |
| 1–7, 9, 10 | walked end to end; what was wrong is in the I rows |
| 8 Traffic case | walked, except a case from a driving licence (covered by `driving-exam.spec.ts`) |
| 11 Citizen accounts, tracker | walked: every tab, lock, unlock, reset link, sign out everywhere, the tracker of a finished application |
| 12 Custom role with a zone | walked: a role with no zone chosen is refused, the zone is pre-filled for the user, the old role ended; signing in as that user by `rbac-custom-role.spec.ts` |
| 13 Homepage → login → application, publish | walked: homepage, service page, login, the form with the citizen's data; a steps block edited, saved as draft and published |
| 14 Chatbot | walked: the next step and the dues of the citizen are right |
| 15 The three looks for workflows 1, 4 and 8, and the Appearance editor | done by browser specs in City File and Path, not by hand (`citizen-apply`, `driving-exam`, `enforcement-qr`, `appearance-editor`; Classic: the full suite), and screenshots of ten pages per look looked at; what was wrong is I-66 to I-68 |
| 16 Assistant limits | walked: another person's application, a NID and "all applicants" get the same neutral refusal; the officer's look-up shows the record with a link. Roles and zones: backend tests |
| 17 Chips and plates (simulator) | walked: every tab, a genuine tap, a replay and an altered tap (blocks the chip by design, ADR-X111; unblocked with a reason). The inspection with a swapped chip and the readers: `chassis-chip.spec.ts`, `tag-readers.spec.ts` |

Not walked by hand: the company's own sign-in (6) and the approval of a second new model (7); `manufacturer.spec.ts` covers both.
