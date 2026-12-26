# RBAC.md — roles, permissions, scopes, approvals

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

> **Revision W (2026-11-25) wins.** Users, roles and scopes gain an **organisation** axis (DSCC, Police, Treasury, Manufacturer, Citizen). The default roles of §4 and the approval chains of §5 are replaced by the organisation roles in **§9** from W1.1; until then the old roles keep working. Every page, action, approval step and settings group is a permission, and who may act on a step is decided in Roles and permissions.

Keycloak proves *who* the user is (SSO, MFA). Django decides *what* they can do: **roles** hold **permissions**, and each role assignment carries a **scope**.

## 1. Model

```
User ──< UserRole (scope_type, scope_ids, valid_from/to) >── Role ──< RolePermission >── Permission (code, kind)
```

- A user may hold several roles; effective permissions = union of roles valid today.
- Scope narrows *data*, not *features*: a permission held under `OP_ZONE=[Z3]` applies only to records in Zone গ.
- Effective scope for a permission = union of the scopes of every role that grants it. `ALL` wins.
- `/api/v1/iam/me/` returns the user plus `permissions: [codes]`, `scopes: {code: [{type, ids}]}` (narrowed grants, one entry per scope type) and `all_scope_codes` (codes held for all of DSCC); the frontend uses it for menus and buttons only — the API re-checks everything.

## 2. Permission kinds

| Kind | Meaning | Example |
| --- | --- | --- |
| PAGE | may open a screen | `page.dashboard`, `page.users` |
| ACTION | may perform an operation | `registration.approve`, `payment.record_counter` |
| FIELD | may see a sensitive field | none since X2.1 (no masking, ADR-X01); the kind stays for later use |
| REPORT | may run/export a report | `report.revenue`, `report.export` |

## 3. Permission catalogue (seeded from `apps/iam/registry.py`)

| Module | Codes |
| --- | --- |
| Dashboard & map | `page.dashboard`, `page.zone_dashboard`, `page.map` |
| Applications | `page.applications`, `application.create_counter`, `application.view`, `application.edit_draft`, `application.verify_documents`, `application.return`, `application.request_clarification`, `application.withdraw` |
| Approvals | `page.approvals`, `approval.act` (on tasks assigned to the user's roles), `approval.escalate`, `approval.reassign`, `approval.view_all` |
| Registration | `page.vehicles`, `registration.approve_final`, `registration.reject`, `registration.issue_documents`, `registration.suspend`, `registration.suspend_for_case` (a suspension linked to an enforcement case, X1.3: `cro`), `registration.cancel`, `registration.transfer`, `registration.print_plate` |
| Person | `page.owners`, `page.drivers`, `person.create`, `person.edit`, `person.verify_nid`, `driver.issue_card`, `driver.apply_licence` (officer, data_entry_operator, administrators); the NID and mobile are shown in full to every reader (X2.1) |
| Garage | `page.garages`, `garage.manage` |
| Fitness | `page.fitness`, `inspection.record`, `fitness.countersign` |
| Finance | `page.revenue`, `invoice.create`, `invoice.cancel`, `payment.record_counter`, `payment.record_dscc`, `payment.record_police`, `payment.reverse`, `reconciliation.manage`, `finance.refund_decide`, `cycle.waive` |
| Enforcement | `page.enforcement`, `scan.perform`, `violation.record`, `case.manage`, `case.view` (read-only cases and evidence, X1.3: `officer`, `cro`), `appeal.decide`. X4.1: `violation.record` also opens the profile of any driving licence (not the list or PDF); `case.action_suspend` and `case.action_fine` are removed (never enforced). X4.2: `accident.manage` (case officer, police and DSCC administrators) moves an accident record; accidents are read with `accident.record`, `accident.manage` or `case.view` |
| Reports | `page.reports`, `report.operations`, `report.revenue`, `report.export`, `report.schedule` |
| Notifications | `notification.templates_manage`, `notification.log_view` |
| Admin | `page.users`, `user.manage`, `user.reset_password`, `page.roles`, `role.manage`, `page.settings`, `settings.rules_manage`, `settings.fees_manage`, `settings.geo_manage`, `geo.area_manage` (R1.2), `geo.area_add_unlisted` (R1.2), `settings.policies_manage`, `page.audit`, `audit.view` |
| Assistant (P8) | `assistant.use` |
| Files (P1.2) | `file.upload` |
| Fleet masters & vehicles (P2.2) | `vehicle.manage`, `settings.fleet_masters_manage` |
| Accidents (P6.3) | `accident.record` |
| Data import (P7.4) | `data.import` |
| GPS — optional (P9.1–P9.2) | `gps.view_live`, `gps.view_tracks`, `gps.manage_devices` |
| Inter-CC sharing (P9.3) | `intercc.manage` |

**Refunds, reconciliation and day-close (W3.2):** an operator of the payee asks for a refund (`payment.record_counter` plus the payee's permission); an administrator decides (`finance.refund_decide`, never the person who asked); the payout is recorded with `reconciliation.manage` and, while `REFUND_REQUIRES_TWO_PEOPLE` is on, by someone other than the asker and the decider. Statement import, line resolution and verifying another operator's counter day need `reconciliation.manage`; an operator closes only their own day (`payment.record_counter`) and cannot verify it.

Who holds which permission by default, every role's rank and organisation: **[the generated section](#roles-and-permissions-as-the-code-defines-them-generated)** at the end, straight from `apps/iam/registry.py` (`DEFAULT_ROLES`). `seed_roles` creates a role only if it does not exist (`--add-missing` adds new grants, `--reset-defaults` re-applies).

Adding a permission = add it to the registry with a role grant, run `seed_permissions` and `seed_roles --add-missing`, add the locale names and `make docs-gen`; `make ci` checks the generated list.

## 4. Default roles (system roles; permissions editable, code not)

The default roles, with their organisation, rank and permissions, are in the [generated section](#roles-and-permissions-as-the-code-defines-them-generated) (X1.5; the Revision R role list that stood here — `admin`, `approver`, `reviewer`, `operator`, `inspector`, `traffic_countersigner`, `enforcement_officer`, `tax_officer` — was replaced in W1.1: see §9 for the mapping). Citizens have no role: they use the citizen API and see only their own records.

Admins create **custom roles** by copying a default role or starting empty, then ticking permissions in the matrix (rows = modules, columns = PAGE/ACTION/FIELD/REPORT, cells = checkboxes per code; a button selects a whole module).

**Modules (X3.5, ADR-X35):** every permission and settings group names one of `registration`, `police_fitness`, `enforcement`, `manufacturer`, `driving`, `garage`, `licensing` (the shared engine), `finance`, `reports`, `administration` (`apps/core/modules.py`). **Licensing roles (X3.5, DSCC):** `licence_verification_officer`, `dl_examiner`, `dl_issuing_officer`, `garage_inspector`, `licence_issuer` hold the licensing engine and the application pages; the module features add their own rights (X4–X7). Since X5.1 the manufacturer chain names `licence_verification_officer` for its document check. **Speedometers (X5.1):** `page.speedometers` (that role, `dscc_admin`, `super_admin`) and `speedometer.manage` (`dscc_admin`, `super_admin`; only when held for all zones). The settings tabs show only what the signed-in user may change; who only reads the settings pages (`page.settings`, the auditor) opens the hub and finds those pages' cards, read-only (audit X3). "Select all" on the Roles page leaves out the rights that change master settings. A module landing page has no permission of its own (each figure and link has). **Manufacturer issue (X5.2):** `manufacturer.issue_licence` (`licence_issuer`, `dscc_admin`, `super_admin`). The company login made at issue gets the role `manufacturer_admin` of its own organisation. The committee member-secretary records the factory visit with `committee.secretary` (no `appointment.schedule`).

## 5. Approval chains (data, editable in Settings → Policies)

The chains are data, seeded by `seed_policies` (`apps/workflow/management/commands/seed_policies.py`):

- **`NEW` and, since X1.4, `REGULARISE`:** form fee → submit → fitness fee → inspection booking → inspection (`police_inspector`) → countersign (`police_countersigner`) → Form-4 → registration fee → DSCC verification (`officer`) → final approval (`cro`, gates `FEE_PAID`, `NID_LIMIT_OK`, `QUOTA_AVAILABLE`) → issuance → collection (`collection_desk`, gate `HANDED_OVER`).
- **`FITNESS_RENEWAL`:** fitness fee → booking → inspection → countersign → Form-4.
- **Services** (`OWNER_CHANGE`, `VEHICLE_CHANGE`, `DRIVER_CHANGE`, `TRANSFER`): service fee → DSCC verification (`officer`).
- `DUPLICATE_PLATE`, `DUPLICATE_BLUE_BOOK` (`officer`); `CANCEL` (`officer` → `cro`); `DRIVER_CARD` (`officer`).

**Fitness W6.2:** `settings.police.fitness` also creates checklist versions (Police → Inspection checklist); the countersign rules (same officer, same division) come from the Police settings and a `POLICE_DIVISION` scope on `fitness.countersign` must contain the application's division (ALL always does); the super administrator is exempt from both countersign rules (ADR-W-029).

**Fitness (P3.3):** `page.fitness` (inspector, traffic), `inspection.record` (inspector), `fitness.countersign` (traffic; also used for refuse and revoke). The Traffic step is completed with `POST …/approval-tasks/{id}/countersign/`, which countersigns the certificate and approves the task together.

Task actions: **Approve** · **Reject** (reason bn/en required; final step only, or any step if policy allows) · **Return for correction** (to applicant) · **Request clarification** (applicant answers; SLA paused) · **Escalate** (pick a user holding a role with a higher rank; the ranks are in the generated section; the task moves, is logged and notifies both) · **Reassign** (`approval.reassign`).

**As built (P3.2):** eligible = holders of the step's role whose scope covers the application's zone (ALL; OP_ZONE by id; WARD when a ward lies in the zone; OFFICE never) and who hold `approval.act`. Inbox tabs: *mine* (given to me or claimed by me), *unclaimed* (role tasks I could take), *all* (`approval.view_all`, zone-scoped). `page.approvals` holders may open the application of a task (detail, progress, timeline, documents) zone-scoped; the full application list still needs `page.applications`. Escalating needs `approval.escalate` and a target holding `approval.act` with a strictly higher-ranked role (reviewer and inspector are both rank 30). Who holds `approval.escalate`, `approval.view_all`, `approval.reassign` and `approval.act` by default is in the [generated section](#roles-and-permissions-as-the-code-defines-them-generated) (`cro` and the administrators escalate and see all; `dscc_admin` also reassigns and acts).

Assignment: a task is assigned to a role (anyone in that role whose scope covers the application's zone may claim it) or to a named user. Claiming locks it for 2 hours.

## 6. Enforcement in code

```python
class RegistrationViewSet(ScopedQuerySetMixin, viewsets.ReadOnlyModelViewSet):
    permission_map = {"list": "page.vehicles", "retrieve": "page.vehicles",
                      "suspend": "registration.suspend", "reinstate": "registration.suspend"}
    scope_field = "op_zone_id"          # how this model maps to a scope
```

- `HasPermission` reads `permission_map[action]`; missing entry = deny (fail closed).
- `ScopedQuerySetMixin` filters by `scope_field` (or `scope_path` like `registration__op_zone_id`, `ward__op_zone_id`).
- X2.1 (ADR-X01): no field permissions. Serializers show the NID (`pii.plain_nid`), mobile, email and address in full to anyone who may open the record; `MaskedField`, the reveal endpoint and `person.view_full_nid` / `person.view_mobile` were removed (migration `iam 0015` drops their grants). Who may open a record is still decided by page permissions and zone scope.
- **Persons are a city-wide master** (P2.1): no zone scope on `person_person`, because de-duplication by NID must see every person. Lists show only non-sensitive columns; vehicle lists inside a person's profile are scoped (P2.4). `dscc_admin` holds them like every other DSCC permission.
- **Vehicles (P2.2)** are scoped through `page.vehicles` (and `vehicle.manage` for writes): OP_ZONE scope → `fleet_vehicle.op_zone_id`; WARD scope → the ward of the vehicle's current primary garage; a vehicle with no zone is visible only to ALL-scope users and to the user who created it (`created_by`). An out-of-scope vehicle is a 404. Implemented in `fleet.selectors.scope_vehicles` (the creator rule cannot be expressed with `ScopedQuerySetMixin`).
- **Garages, charging points and parking areas** are scoped by their ward (OP_ZONE → `ward__op_zone_id`, WARD → `ward_id`); read `page.garages` or `page.map`, write `garage.manage`. Manufacturers and models: read `page.settings`, write `settings.fleet_masters_manage`. **X7.3:** a garage is created **only** by a licence — the endpoint refuses a hand-made row (`GARAGE_CREATION_RETIRED`), so `garage.manage` writes the charging points, the parking areas and the places' **status**; the garage's own licence columns are **not writable** by anyone (they are the licence's mirror).
- **Applications (P2.3):** list/detail need `page.applications` or `application.view`, scoped by `op_zone_id` (OP_ZONE) with two extra rules: the **creator always sees their own applications** (and a form that is not submitted and has no zone yet, a draft or a bought form, is its creator's alone, also for all-zone staff, W5 audit) (a counter operator's OFFICE scope cannot map to a zone) and a draft with no zone yet is creator-only. Drafts and wizard steps need `application.create_counter` (own drafts) or `application.edit_draft` (others' drafts in scope); submit and withdraw follow the same codes. The wizard's own lookups (`/workflow/wizard/…`) need only `application.create_counter`, so the `operator` role (no `page.vehicles`, `page.garages`, `garage.manage`) can finish the whole flow; submit performs the internal creation of the person, vehicle, garage and assignments under that single permission. Role grants are unchanged. Application documents are downloadable by staff holding `page.applications`.
- The codes `vehicle.manage`, `settings.fleet_masters_manage`, `garage.manage`, `page.garages` already existed (P1.2); P2.2 added none. Note: `operator` holds `vehicle.manage` but not `page.vehicles`, so an operator can create a vehicle but not list or open it; revisit for the assisted-entry wizard (P2.3). Vehicle photos are downloadable by staff holding `page.vehicles`.
- Tests: every viewset has a test for (no permission → 403), (permission, out-of-scope record → 404), (permission, in scope → 200).

## 7. User administration rules

- Create user: email (login + notifications), phone, full name bn/en, job role, designation, posting office, initial roles + scopes, temporary password (or emailed setup link). MFA enrolment forced at first login.
- Reset password: temporary password + `UPDATE_PASSWORD` required action; audit.
- Disable instead of delete. Disabling in Django disables in Keycloak and revokes sessions.
- An admin cannot remove their own `admin` role or disable themselves.
- **`admin` and `super_admin` hold every permission (decision of 2026-11-24, ADR-R-020).** `seed_roles` re-adds any permission either lost, and new permissions go to both after each release. The only difference left is rank (80 vs 90) in the appeals and escalation rank rules. The approval engine still needs the step's role code to act on a task, so the seeded administrators also hold the chain roles (`seed_admins`).
- Role changes take effect within 60 s (permission cache) and are audited.

## Notifications (P3.6)

`notification.templates_manage` (templates, event rules) and `notification.log_view` (delivery log, resend) are as seeded; any signed-in user reads and clears only their own in-app notifications. Default rules also notify role holders in the event's zone (`ZONE_ROLE:`) and holders of a permission (`PERMISSION:`, used for admin alerts).

## Appeals and requests (P3.5)

- `appeal.decide` is held by `cro`, `dscc_admin` and `super_admin`. It is necessary but not sufficient: the decider's **highest role rank must be strictly greater** than the rank of the user who rejected the application (a `cro`, rank 50, cannot overrule another `cro`; `dscc_admin` 80 and `super_admin` 90 can). Nobody can decide their own rejection. The appeals list is scoped by the application's zone.
- `officer` holds `registration.transfer` and `registration.cancel` (P3.5) next to `registration.issue_documents` / `registration.print_plate`: the counter may start a transfer, a cancellation or a duplicate; the approval chains decide them.
- A citizen may start a duplicate, a cancellation or a transfer only for a vehicle they currently own (object-level 404) and file an appeal only for their own rejected application.

---

## 8. Revision R additions (design; seeded by the sub-phase in brackets)

New role **`police`** (rank below `inspector`): scope ALL zones; PAGE `page.owners`, `page.vehicles`; ACTION none; may view owner and vehicle profiles, photos and documents (R-D40), the **full NID** (since X2.1 every reader sees it; ADR-X01), and the QR landing page; staff login with MFA, session 30 days `[R2.2]`. **As built:** permissions the common base (`page.dashboard`, `file.upload`, `staff.edit_own_profile`) + `page.owners`, `page.vehicles`, `profile.view_via_qr`; every role holding `page.owners` or `page.vehicles` also gets `profile.view_via_qr`; role rank 5. `profile.view_via_qr` is held by every role that has `page.owners` or `page.vehicles` (pinned by a test).

New permission codes (names are proposals, final in the sub-phase): `staff.edit_own_profile` (every staff role; final), `staff.manage_profiles`, `settings.signatory_manage` (admin only; final, catalogue now 86) `[R2.1]`; `profile.view_via_qr` (R2.2, final), `document.view` (R2.3, final: every staff role incl. police and auditor; catalogue 88) `[R2.2/R2.3]`; `chassis.view` (R3.1, final, ACTION kind; admin, super admin, approver, reviewer, officer, operator, police, auditor), `chassis.manage` and `chassis.import` (R3.1, final; admin and super admin only; catalogue 91), no new permission in R3.2: the add-to-master question goes to whoever approves the final step (`approval.act`), who may add a record to the master through that dialog **without holding `chassis.manage`** (a deliberate exception: the approver decides, the record is audited) and the lookup is open to `application.create_counter` and to citizens (R3.2, see ADR-R-016); `person.nid_verify` (R3.3, final: operator, reviewer, officer, approver, admin; catalogue 92; separate from the older `person.verify_nid` that records a manual verification); `finance.tax_manage` (R4.1, final: admin and super admin; catalogue 93), `settings.number_format_manage` (R5.1, final, ACTION kind; admin and super admin; catalogue 96), `finance.mushak_view` and `finance.mushak_cancel` (R4.2, final, ACTION kind; view: super admin, admin, tax officer, approver, auditor; cancel: super admin, tax officer, approver; catalogue 95; the BIN is edited with `finance.tax_manage`) `[R4.2]`; `report.vat` `[R5.1]`; `settings.plate_manage` (R5.2, final, ACTION kind; admin and super admin; catalogue 97), `registration.print_card` (R5.3, final; officer and admin) and `settings.card_manage` (R5.3, final; admin and super admin; catalogue 99); `registration.print_plate` and `registration.print_card` (already catalogued: plate print; card print is new) `[R5.2/R5.3]`; `application.create_owner_change`, `application.process_owner_change` `[R6.1]`; `settings.areas_manage` `[R1.2]`.

Staff profile rule (R-D29): staff edit only basic changeable fields of their own profile; `admin` edits the rest. The same officer may claim, update and approve an owner-information change (R-D38), so that policy has one step with no separation-of-duties check.

**As built (R1.2):** `geo.area_manage` (admin, super_admin) edits areas, the per-ward text box, imports and overrides an area's colour zone; `geo.area_add_unlisted` (admin, approver, reviewer, super_admin) works the "Unlisted areas" queue. Both are zone/ward-scoped like the other geography permissions; import and batch rollback need the permission for all of DSCC. The catalogue now has 83 codes.

**Administrators act on every approval task (2026-11-24, ADR-R-022).** `admin` and `super_admin` can decide any open approval task of any step, zone and named assignee (`engine.can_act`, `approval_selectors._role_q`); only the task's `excluded_user` rule still applies. Audit rows record who acted.

## 9. Revision W: organisations and roles (built in W1.1 unless stated)

Source: `docs/REVISION_W.md` §1, ADR-W-001, ADR-W-008.

| Organisation | Default roles (editable) | Receives money |
| --- | --- | --- |
| DSCC | `dscc_admin`, `data_entry_operator`, `officer`, `cro`, `finance_officer`, `collection_desk`, `report_viewer`, `auditor` | form, registration, renewal and service fees |
| Bangladesh Police (Traffic) | `police_admin`, `police_inspector`, `police_countersigner`, `police_operator`, `case_officer`, `police_viewer` | nothing directly |
| Government treasury | payee only, no users | fitness fees, fines, VAT on them |
| Manufacturer (one organisation per company) | `manufacturer_admin`, `manufacturer_user` | nothing |
| Citizen | implicit (own account, one per NID) | pays |
| System | `super_admin` (seeded from `.env`) | n/a |

- **Mapping of today's roles:** `reviewer` → `officer` (by way of `verification_officer`, merged into `officer` in X10.1), `approver` → `cro`, `operator` → `data_entry_operator`; `inspector`, `traffic_countersigner` and `police` move to the Police organisation.
- **Kind rule:** a role carries `organisation_kind` and can be granted only to users of that kind (database check + service check); `is_org_admin` marks the organisation's admin role.
- **Delegation:** an organisation admin creates, edits and deactivates users and assigns roles only inside its own organisation and only roles of its kind (`org.user_manage`); super admin acts everywhere. Users are created by admins; only citizens register themselves.
- **Committee seats (X3.4, ADR-X34):** a role of kind `COMMITTEE` (`committee_member`, `committee_chair`, or a custom one the super admin makes) is held by Committee-organisation users and may also be held by DSCC and Police users (database trigger and `role_fits`). Voting, deciding and the member-secretary's work need the permission **and** the seat in that committee. A committee role gives its permissions **without any scope**: it never widens what a DSCC or Police user may see. Committee-organisation accounts are managed, and committee roles granted, by the super admin and the DSCC administrator (`org.user_manage`); only the super admin edits the committee roles. A police administrator manages neither, even one who sits on a committee.
- **Scopes:** `ALL`, `OP_ZONE`, `WARD`, `OFFICE` plus `POLICE_DIVISION` and `MANUFACTURER`. Organisation-owned data (manufacturer chassis, police tasks) is filtered by organisation as well as by scope.
- **New permission codes (names fixed by the prompts):** `org.user_manage` (W1.1); `settings.dscc.<group>`, `settings.police.<group>`, `settings.system` (W1.2); `notification.manage` (W2.2, built: the notification matrix; super admin and DSCC admin only); `payment.record_dscc`, `payment.record_police` (W3.1); `form.mark_legacy_paid` (W5.2, built: DSCC admin and super admin; mark a paper form sold before the system, with a remark; also opens the report `forms-outside-system` together with `report.operations`); `registration.handover` (W7.2). Others (chassis verify/approve, booking, countersign, cases, reports) are named in their sub-phase and added to `apps/iam/registry.py`.
- **Report builder (W11.1):** `page.dashboard` protects builder endpoints; each dataset additionally requires its matching read permission (`page.applications`, `page.fitness`, `page.police_bookings`, `page.vehicles`, `page.owners`, `page.drivers`, chassis, case, or accident permission; revenue datasets require revenue access). Rows use the effective scopes attached to that same permission. Saved definitions are organisation-local and shared definitions are read-only to colleagues; only the creator may edit, delete, or change sharing. Export creation, status, and download require `report.export`; an export can only be viewed/downloaded by its requester.
- **Header box:** name, role(s), designation/rank (`rank_bn/en`), zone or division, organisation (`/api/v1/iam/me/`).
- **Audit:** every create/update/delete in the admin services writes `core_audit_log`; a test walks all admin services (W1.1).
- **`admin` today** holds every permission (ADR-R-020); W1.1 replaces it with `dscc_admin` (DSCC groups only) and `police_admin` (Police groups only); `super_admin` keeps everything.

**Manufacturer people and documents (audit W4):** the manufacturer roles do not hold `document.view`, and `core.files.can_access` lets a user of a MANUFACTURER organisation read only the files they uploaded and the pictures of their own organisation's chassis, whatever role they are given.

**Chassis review (W4.2, ADR-W-022):** `chassis.verify` (verification officer: Verified / Returned / Rejected) and `chassis.approve` (CRO: Approve / Disapprove), with page `page.chassis_review`; both are ordinary permissions, so any role can be given them. `dscc_admin` holds them. A user with only one sees only that step.

### 9.1 As built in W1.1

- **Super administrator (ADR-W-025):** `admin@dscc.local` (setting `SUPER_ADMIN_EMAIL`) is repaired after every migrate and start, cannot be disabled or limited from the API, signs in on both portals, and acts as a manufacturer (`X-Act-As-Manufacturer`) or a citizen (`X-Act-As-Citizen`); each use is audited.
- **Roles (17 of the 18 seeded in W1.1 remain):** DSCC `dscc_admin` (80), `cro` (50), `finance_officer` (30), `officer` (20; holds the former Reviewer role too since X10.1), `collection_desk` (15), `data_entry_operator` (10), `report_viewer` (5), `auditor` (0); Police `police_admin` (70), `police_countersigner` (40), `police_inspector` (30), `case_officer` (30), `police_operator` (10), `police_viewer` (5); Manufacturer `manufacturer_admin` (60), `manufacturer_user` (10); System `super_admin` (90). `dscc_admin` still holds every permission (the DSCC settings groups arrive in W1.2); `police_admin` holds the union of the police roles plus user and role management; `manufacturer_admin` holds user and role management plus the portal permissions `page.manufacturer` and `manufacturer.chassis_manage` (W4.1, catalogue 113; `manufacturer_user` holds the two without user management). Neither holds `chassis.view`: the staff chassis pages are DSCC's.
- **Where kinds are enforced:** the service layer (`check_can_grant`: the role's kind must fit the target user's organisation, and an organisation admin may only grant roles of their own kind) **and** the database (trigger on `iam_userrole`, `iam_user.organisation_id` and `iam_role.organisation_kind`). A citizen can hold no role at all.
- **Delegation:** the super admin manages every organisation; any other administrator only the users and roles of their own organisation. Lists are filtered (a user or role of another organisation is a **404**, never a 403); direct service calls across organisations raise `ORG_FORBIDDEN` (403). An organisation admin creates roles only of their own kind and cannot give a role permissions they do not hold themselves (`PERMISSION_CEILING`). Only the super admin creates or edits organisations (`org.manage`) and edits roles of another kind; one organisation exists per kind except manufacturers (one each, created with the manufacturer from W4.1).
- **DSCC oversight of organisation-owned data:** `scoping.organisation_queryset(qs, user, field)` gives the super admin and DSCC users all rows and everyone else only their own organisation's rows (manufacturer chassis lists, police tasks); used by the sub-phases that add such data.
- **Scopes:** `MANUFACTURER` ids are validated against manufacturer organisations; `POLICE_DIVISION` ids are validated against active police divisions (the `police` app installs the validator, W6.1).
- **Police booking (W6.1):** `page.police_bookings` (list and open bookings; police inspector, countersigner, operator, administrator; DSCC administrators see all, read only), `booking.manage` (confirm, move, cancel, no-show, claim; inspector, operator, administrator), `slot.manage` (publish and close slots; same roles), `division.manage` (divisions, ward map, places, routing by hand; police administrator only), `registration.handover` (W7.2: start, resend, verify and cancel the document handover; collection desk, DSCC administrators; the registration must be in the officer's scope), `application.change_garage` (W7.1: the verification officer changes the applicant's garage on an application they hold a task for; DSCC administrators), `page.police_dashboard` (W6.3: the police dashboard and map; every police role, same scope rule as bookings; DSCC roles do not get it). Booking lists use `scope_queryset` with the `POLICE_DIVISION` scope (`division_id`); `ALL` sees every division; an `OP_ZONE` or `WARD` assignment sees nothing (fails closed). A police role is normally granted with `POLICE_DIVISION` and the officer's division(s).
- **Administrator override:** the approval engine lets `dscc_admin` and `super_admin` act on every task (ADR-R-022). Police roles cannot be held by DSCC users, so the seeded DSCC administrators reach police steps through this override.
- **Super admin:** `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` in `.env`; the one-shot `seed-admins` service runs `seed_super_admin`, which creates or updates the Keycloak user (permanent password, TOTP at first sign-in) and the Django user (role `super_admin`, DSCC organisation). Nothing is printed, logged or audited about the password. Production keeps `bootstrap_admin` (`BOOTSTRAP_ADMIN_*`).
- **New permissions:** `org.user_manage` (organisation admins; the existing user and role endpoints also need `user.manage` / `role.manage`) and `org.manage` (organisations; super admin only in practice).

### 9.2 Settings permissions (W1.2)

`settings.dscc.registration`, `settings.dscc.citizen`, `settings.dscc.licence`, `settings.dscc.garage` (X1.2), `settings.dscc.city` (X2.5), `settings.dscc.driving` (X6.1), `settings.dscc.chassis` and `settings.dscc.refund` (X9.1 H.4 (4) — the two groups that moved to the module that reads them) (DSCC), `settings.police.fitness`, `settings.police.countersign`, `settings.police.assignment` (Police) and `settings.system` (System) control the generic master settings (registry in `core/settings_registry.py`). `dscc_admin` now holds every permission **except the Police and System ones** (ADR-R-020 narrowed by ADR-W-015); `police_admin` holds the Police groups; `super_admin` holds all. Police admins do not hold `page.settings`, so the DSCC pages stay closed to them and the hub shows only the tabs of the Police settings (Police fitness, Traffic enforcement). Structured settings keep their own permissions (`settings.number_format_manage`, `settings.plate_manage`, `settings.card_manage`, `settings.signatory_manage`, `finance.tax_manage`, `settings.fleet_masters_manage`).

**A settings group decides the tab and the permission.** The group a setting sits in gives it its
module (the tab it shows under) and its permission (`settings.<owner>.<group>`). Moving a setting
to another group therefore changes **who may change it** — which is why the two groups added in
X9.1 H.4 (4) (`chassis` → the Manufacturer module, `refund` → the Finance module) came with their
own permissions.

### 9.3 Application stages (W5.1)

- Officer stages of the NEW_REGISTRATION policy are tasks for a role (and its organisation kind): INSPECTION → `police_inspector`, COUNTERSIGN → `police_countersigner`, VERIFICATION → `officer`, FINAL_APPROVAL → `cro`, COLLECTION → `collection_desk`. Payment, booking, system and applicant stages create no officer task.
- `collection_desk` now holds `page.approvals` and `approval.act` (it acts on the COLLECTION task; W7.2 adds the OTP handover screen). Re-run `seed_roles --add-missing` on an existing database.
- The staff tracker (`GET /workflow/applications/{id}/tracker/`) needs the application view permissions (`page.applications` + `application.view`, or `page.approvals`) inside the zone scope; the citizen tracker is the owner's only (no permission, object-level check; others get 404).
- The DSCC setting `DECISION_ESCALATE_ON_DUE` is in the `settings.dscc.registration` group.

**Request approval checks (Phase W8 audit).** Whatever a policy step lists, a request on an existing registration is refused at approval unless the registration is still live; a service request also needs its fee paid (a reversed payment counts as unpaid) and the same owner as when it was made; a transfer needs its fee paid and a buyer who may take it; a change of the owner's name needs its proof document marked verified. These checks cannot be removed by editing a policy.

**Counter services (Phase W8 audit, ADR-W-038):** `officer` also holds `application.create_counter` and `data_entry_operator` also holds `page.vehicles`, so both reach the service buttons on the vehicle page. A transfer or cancellation, a QR re-issue, a document regeneration and a counter fitness renewal are scoped by their own permission, never by the (often wider) vehicles page. An existing database gets the grants with `seed_roles --add-missing`.

## Manufacturers, garages, driver licences — who holds what by default (read from `iam/registry.py`, 30 Nov 2026; `super_admin` holds everything)

| Permission | Default roles |
| --- | --- |
| `manufacturer.chassis_manage` | `manufacturer_admin`, `manufacturer_user` (own organisation only), `dscc_admin` |
| `manufacturer.apply` (X5.3) | `manufacturer_admin`: renewal, a new model or a larger quota for the own company. `model.review` (X1.1) is retired |
| `manufacturer.sales` (X5.4) | `manufacturer_admin`, `manufacturer_user`: record a sale, make a new sale code (own organisation only; `dscc_admin` holds it too) |
| `chassis.unfreeze` (X5.4) | `dscc_admin`, `cro`, `officer`; refused to any manufacturer-organisation user |
| `chassis.view` | `dscc_admin`, `cro`, `officer`, `data_entry_operator`, `collection_desk`, `auditor`, `police_admin`, `police_operator`, `police_viewer` |
| `chassis.verify` / `chassis.approve` | `officer` / `cro` (and `dscc_admin`) |
| `chassis.manage` | `dscc_admin` |
| `page.garages` | `dscc_admin`, `officer`, `auditor` |
| `garage.manage` (garages, charging points, parking areas, their status) | `dscc_admin`, `officer` |
| `driver.apply_licence` | `dscc_admin`, `officer`, `data_entry_operator` |
| `driver.issue_card` | `dscc_admin`, `officer` |

There is no separate permission to approve a garage, and the licence's one approval step is the `officer` role's. Zone-limited officers cannot see driver-licence requests (open item).

### The garage and charging point licence (X7.1, ADR-X56)

X7.1 adds **no new permission** and **no new role**: it reuses the licensing roles the X3.5
revision-X roles already defined, and puts the garage application through them.

| Right | Who holds it | What it opens |
| --- | --- | --- |
| `application.create_counter` | `data_entry_operator` (and `dscc_admin`) | `/garage/counter/applications/` — the counter entry of a garage or charging point application (ADR-X56) |
| `page.applications` + `application.view` | `licence_verification_officer`, `garage_inspector` (via `_LICENCE_STAFF`) | the review page of the application |
| `approval.act` + `page.approvals` | `licence_verification_officer` (via `_DECIDER`) | the verification step: approve, return or reject |
| `application.verify_documents` | `licence_verification_officer` | the document check on the verification step |
| `person.nid_verify` | `licence_verification_officer` | the NID check against the mock portal, shown in the garage's verification panel |
| `page.appointments`, `appointment.schedule`, `page.checklists`, `checklist.fill` | `garage_inspector` | the site visit and its checklist (the visit's own screen is **X7.2**) |

The chain is `SUBMIT → VERIFICATION (licence_verification_officer) → SITE_VISIT
(garage_inspector)`. The **CRO's decision**, the `GAR_LIC` fee and the licences are **X7.2** — so
no `cro` right is needed for X7.1, and the `licence_verification_officer` cannot issue the
licence.

### The garage and charging point licence — the visit, the decision and the licences (X7.2, ADR-X58)

X7.2 adds **no new permission** and **no new role**. The tail of the chain uses the rights the
revision-X roles already hold:

| Right | Who holds it | What it opens |
| --- | --- | --- |
| `page.applications` + `application.view` | `garage_inspector` (via `_LICENCE_STAFF`) | the **inspector's list** (`/garage/site-visit/applications/`) and the review page |
| `page.appointments`, `appointment.schedule`, `page.checklists`, `checklist.fill` | `garage_inspector` | the site visit's booking and the site's checklist — the inspector's own screen (`/garage/site-visit`) shows the shared X3.3 panels |
| `approval.act` + `page.approvals` | `cro` (via `_DECIDER`) | the **decision** on the garage application: approve, return or reject, with the gates `VISIT_DONE` and `CHECKLISTS_PASSED` |
| `page.licences` | `garage_inspector`, `cro` (via `_LICENCE_STAFF`) | the licence list and a licence's profile |

The **licence fee** and the **issue** are the chain's own stages (a payment stage and a system
stage) — they need no right of their own, and the `licence_verification_officer` cannot reach
them: the decision belongs to the **CRO** alone.

### The garage licences in the registration and on the map (X7.3, ADR-X59)

X7.3 adds **no new permission** and **no new role**. It changes **what** the existing rights may
do:

| Right | Who holds it | What it opens (X7.3) |
| --- | --- | --- |
| `page.garages` | `auditor`, `dscc_admin`, `garage_inspector`, `officer` | the garage list, now with each garage's **licence number** and **licence status** where the approval number used to be |
| `garage.manage` | `dscc_admin`, `officer` | the charging points, the parking areas and the places' status — **not** the garage's licence columns, and **not** a hand-made garage |
| `page.map` | the roles that hold it | the map, whose garage markers are coloured by the **licence** status and whose tooltip shows the licence number |

The **garage creation** is gone: `POST /geo/garages/` is refused with `GARAGE_CREATION_RETIRED`
(403) for every role, `dscc_admin` and `super_admin` included — a garage comes only from the
licence application (X7.1–X7.2). A **charging point** and a **parking area** keep their manual
creation under `garage.manage`.

The **pickers** (`GET /citizen/garages/approved/` for the citizen's registration and
`GET /workflow/wizard/garages/` for the counter's) offer only the garages whose licence is
**live** and that are **not full**; they are reads, so they need the same right as the garage list.
The
**registration form** refuses a garage without a live licence (`GARAGE_LICENCE_INACTIVE`) — and for
an **online citizen** the refusal is **neutral** (rule 19), so the citizen learns nothing about
another record.

## 10. X10.1: one Officer, custom roles, zones, menus and the tested matrix (ADR-X82)

- **Reviewer merged into Officer.** `verification_officer` is gone from the default roles: `officer` holds the union of both roles' rights (verify documents, return, ask for clarification, check a NID; profiles, garages, applications, issuing documents) and the reviewer's rank (30). The data migration `iam/0023` gave every reviewer assignment an `officer` assignment with the same scope and validity and deactivated the reviewer role (the row and its old assignments stay as history); `workflow/0020` moved policy steps, application steps and tasks, `notify/0007` the `ZONE_ROLE:` notification rules. All three are reversible (each writes its ledger into one audit row). A retired role cannot be switched on again (`ROLE_RETIRED`). Where this document says `verification_officer` above, read `officer`.
- **The human's names** map onto the codes: Super admin `super_admin`, Admin `dscc_admin`, Operator `data_entry_operator`, Officer `officer`, Inspector `police_inspector`, Traffic countersigner `police_countersigner`, Approver `cro`, Tax officer `finance_officer`, Enforcement officer `case_officer`, Auditor `auditor`. The descriptions say so. `dscc_admin` keeps every right except the Police and System settings and still acts on every task (ADR-R-022 stands, the human's decision of 2026-12-08).
- **Who edits which role.** Only the super admin edits the `super_admin` and `dscc_admin` roles; an organisation admin edits the roles of their own organisation kind and never hands out a right they lack (the ceiling), so nobody widens their own role.
- **Custom roles.** Roles page → "নতুন রোল": code, names, descriptions, organisation kind (super admin only), permissions by module (tick a module or a kind, search), **default zones** (all zones, or chosen operating zones, wards or offices), copy from an existing role. A role is deactivated (not deleted) while users hold it; a role never assigned can be deleted.
- **Zones live on the assignment** (`iam_userrole.scope_type` / `scope_ids`). The role's `default_scope_type` / `default_scope_ids` only pre-fill a new assignment, which may be narrowed or changed. "All zones" is `ALL`.
- **Menus and pages.** Every menu item, route and module page needs its permission; the dashboard needs `page.dashboard` (a user without it lands on their first allowed page); a direct link to a forbidden page shows the 403 page and the API answers 403. Changes apply at the user's next request (the access cache is bumped on every save).
- **Tested** by `iam/tests/test_x101_rbac.py`: every API operation names a permission or is in the documented allowlist (public, signed-in self-service, citizen), the matrix below (each permission checked on the seeded role, and each page on one API operation that needs it), the zone test (zone A cannot reach zone B; all zones can), the merge migration both ways, the cache, and that an admin cannot widen their own role. Frontend: the menu per role and the route guard; e2e `rbac-custom-role.spec.ts` (a custom role with driving pages and zone 1) and `rbac.spec.ts`. **Other identical roles:** checked 2026-12-08 — after the merge no two default roles hold the same permission set, so nothing else was merged.

**The role matrix** (generated from `apps/iam/role_matrix.py`, which the test reads; `—` = none). A page is a `page.*` right; an action any other.

<!-- BEGIN GENERATED: role_matrix -->

| Role | Pages allowed | Pages refused | Actions allowed | Actions refused |
| --- | --- | --- | --- | --- |
| `super_admin` | `page.dashboard`, `page.users`, `page.roles`, `page.settings`, `page.police_dashboard`, `page.manufacturer` | — | `role.manage`, `settings.system`, `citizen_account.set_password` | — |
| `dscc_admin` | `page.dashboard`, `page.users`, `page.roles`, `page.audit`, `page.settings`, `page.revenue`, `page.applications` | — | `user.manage`, `role.manage`, `audit.view`, `approval.act` | `settings.system`, `settings.police.fitness`, `citizen_account.set_password` |
| `data_entry_operator` | `page.dashboard`, `page.applications`, `page.owners`, `page.revenue` | `page.users`, `page.roles`, `page.audit`, `page.approvals`, `page.police_dashboard`, `page.manufacturer` | `application.create_counter`, `person.create`, `payment.record_counter` | `approval.act`, `invoice.cancel`, `role.manage` |
| `officer` | `page.dashboard`, `page.applications`, `page.approvals`, `page.owners`, `page.garages`, `page.chassis_review` | `page.users`, `page.roles`, `page.audit`, `page.police_dashboard`, `page.manufacturer` | `application.verify_documents`, `application.return`, `application.request_clarification`, `person.nid_verify`, `registration.issue_documents` | `registration.approve_final`, `invoice.cancel`, `role.manage`, `fitness.countersign` |
| `police_inspector` | `page.fitness`, `page.police_bookings`, `page.police_dashboard` | `page.users`, `page.applications`, `page.revenue`, `page.manufacturer` | `inspection.record`, `scan.perform`, `violation.record`, `case.view` | `fitness.countersign`, `approval.escalate`, `case.manage` |
| `police_countersigner` | `page.fitness`, `page.police_dashboard` | `page.users`, `page.applications`, `page.manufacturer` | `fitness.countersign` | `inspection.record` |
| `cro` | `page.applications`, `page.approvals`, `page.enforcement` | `page.users`, `page.roles`, `page.police_dashboard`, `page.manufacturer` | `registration.approve_final`, `registration.reject`, `approval.escalate`, `registration.suspend`, `appeal.decide` | `invoice.cancel`, `role.manage` |
| `finance_officer` | `page.revenue`, `page.reports` | `page.users`, `page.applications`, `page.approvals`, `page.police_dashboard`, `page.manufacturer` | `invoice.create`, `invoice.cancel`, `cycle.waive`, `report.revenue`, `finance.refund_decide` | `approval.act`, `registration.approve_final` |
| `case_officer` | `page.enforcement`, `page.vehicles` | `page.users`, `page.applications`, `page.revenue`, `page.manufacturer` | `case.manage`, `violation.record` | `approval.act`, `invoice.create` |
| `auditor` | `page.dashboard`, `page.audit`, `page.users`, `page.revenue`, `page.police_dashboard` | — | `audit.view` | `user.manage`, `role.manage`, `approval.act`, `invoice.create`, `payment.record_counter` |
| `dl_examiner` | `page.appointments`, `page.checklists`, `page.licences` | `page.users`, `page.revenue`, `page.police_dashboard`, `page.manufacturer` | `appointment.schedule`, `checklist.fill`, `approval.act` | `application.verify_documents`, `invoice.create` |
| `committee_member` | `page.committee` | `page.dashboard`, `page.applications`, `page.users` | `committee.vote` | `committee.decide`, `approval.act` |

<!-- END GENERATED: role_matrix -->

## Roles and permissions as the code defines them (generated)

From `apps/iam/registry.py` (`make docs-gen`; `make ci` fails when it is out of date). The database may differ where an administrator changed a role. This section wins over any older table above.

<!-- BEGIN GENERATED: rbac -->

### Default roles (24)

| Role | Name | Organisation | Rank | Permissions |
| --- | --- | --- | --- | --- |
| `committee_chair` | Committee chair | COMMITTEE | 0 | 9 |
| `committee_member` | Committee member | COMMITTEE | 0 | 8 |
| `dscc_admin` | DSCC administrator | DSCC | 80 | 182 |
| `cro` | CRO | DSCC | 50 | 44 |
| `dl_examiner` | Driving examiner | DSCC | 30 | 15 |
| `dl_issuing_officer` | Driving licence issuing officer | DSCC | 30 | 11 |
| `finance_officer` | Finance officer | DSCC | 30 | 22 |
| `garage_inspector` | Garage inspector | DSCC | 30 | 15 |
| `licence_issuer` | Licence issuer | DSCC | 30 | 11 |
| `licence_verification_officer` | Licence verification officer | DSCC | 30 | 15 |
| `officer` | Officer | DSCC | 30 | 54 |
| `collection_desk` | Collection desk | DSCC | 15 | 22 |
| `data_entry_operator` | Data entry operator | DSCC | 10 | 22 |
| `report_viewer` | Report viewer | DSCC | 5 | 8 |
| `auditor` | Auditor | DSCC | 0 | 39 |
| `manufacturer_admin` | Manufacturer administrator | MANUFACTURER | 60 | 14 |
| `manufacturer_user` | Manufacturer user | MANUFACTURER | 10 | 7 |
| `police_admin` | Police administrator | POLICE | 70 | 51 |
| `police_countersigner` | Police countersigner | POLICE | 40 | 16 |
| `case_officer` | Case officer | POLICE | 30 | 22 |
| `police_inspector` | Police inspector | POLICE | 30 | 26 |
| `police_operator` | Police operator | POLICE | 10 | 16 |
| `police_viewer` | Police viewer | POLICE | 5 | 9 |
| `super_admin` | Super administrator | SYSTEM | 90 | 189 |

### Permissions (189) and the default roles that hold them

`super_admin` holds every permission and is not repeated.

| Code | Module | Kind | Name | Default roles |
| --- | --- | --- | --- | --- |
| `appearance.manage` | administration | ACTION | Appearance and colours | dscc_admin |
| `appearance.publish` | administration | ACTION | Publish an appearance | dscc_admin |
| `assistant.use` | administration | ACTION | Use assistant | auditor, case_officer, cro, dscc_admin, finance_officer, officer, police_admin, police_countersigner, police_inspector |
| `assistant.view_log` | administration | ACTION | View the assistant's unanswered questions | dscc_admin |
| `audit.view` | administration | ACTION | View audit data | auditor, dscc_admin |
| `citizen_account.edit_login` | administration | ACTION | Change a citizen's login details | dscc_admin |
| `citizen_account.edit_profile` | administration | ACTION | Edit a citizen's personal details | dscc_admin |
| `citizen_account.lock` | administration | ACTION | Lock and unlock a citizen account | dscc_admin |
| `citizen_account.logout` | administration | ACTION | Sign a citizen out everywhere | dscc_admin |
| `citizen_account.relink` | administration | ACTION | Link a citizen account to another person | dscc_admin |
| `citizen_account.reset_password` | administration | ACTION | Send a citizen a password reset link | data_entry_operator, dscc_admin |
| `citizen_account.set_password` | administration | ACTION | Set a citizen's temporary password | (super_admin only) |
| `data.import` | administration | ACTION | Import data | dscc_admin |
| `file.upload` | administration | ACTION | Upload files | case_officer, collection_desk, committee_chair, committee_member, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, finance_officer, garage_inspector, licence_issuer, licence_verification_officer, manufacturer_admin, manufacturer_user, officer, police_admin, police_countersigner, police_inspector, police_operator, police_viewer, report_viewer |
| `geo.area_add_unlisted` | administration | ACTION | Add unlisted areas | cro, dscc_admin, officer |
| `geo.area_manage` | administration | ACTION | Manage areas (mahallas) | dscc_admin |
| `gps.manage_devices` | administration | ACTION | Manage GPS devices | dscc_admin |
| `homepage.manage` | administration | ACTION | Homepage management | dscc_admin |
| `homepage.publish` | administration | ACTION | Publish the homepage | dscc_admin |
| `intercc.manage` | administration | ACTION | Manage inter-CC exchange | dscc_admin |
| `notification.log_view` | administration | ACTION | View notification log | dscc_admin |
| `notification.manage` | administration | ACTION | Manage the notification matrix | dscc_admin |
| `notification.sms_log_view` | administration | ACTION | View the SMS log | dscc_admin |
| `notification.templates_manage` | administration | ACTION | Manage notification templates | dscc_admin |
| `org.manage` | administration | ACTION | Manage organisations | dscc_admin |
| `org.user_manage` | administration | ACTION | Manage the organisation's users | dscc_admin, manufacturer_admin, police_admin |
| `page.audit` | administration | PAGE | Audit log | auditor, dscc_admin |
| `page.citizen_accounts` | administration | PAGE | Citizen accounts | auditor, data_entry_operator, dscc_admin |
| `page.roles` | administration | PAGE | Roles & permissions | auditor, dscc_admin, manufacturer_admin, police_admin |
| `page.settings` | administration | PAGE | Settings & rules | auditor, dscc_admin |
| `page.users` | administration | PAGE | Users | auditor, dscc_admin, manufacturer_admin, police_admin |
| `role.manage` | administration | ACTION | Manage roles | dscc_admin, manufacturer_admin, police_admin |
| `settings.dscc.appearance` | administration | ACTION | Appearance settings | dscc_admin |
| `settings.dscc.city` | administration | ACTION | City identity settings | dscc_admin |
| `settings.dscc.tags` | administration | ACTION | Smart plate and chip settings | dscc_admin |
| `settings.geo_manage` | administration | ACTION | Manage geography & offices | dscc_admin |
| `settings.policies_manage` | administration | ACTION | Manage approval policies | dscc_admin |
| `settings.rules_manage` | administration | ACTION | Manage rules | dscc_admin |
| `settings.signatory_manage` | administration | ACTION | Manage signatories | dscc_admin |
| `settings.system` | administration | ACTION | System settings | (super_admin only) |
| `staff.edit_own_profile` | administration | ACTION | Edit own profile | case_officer, collection_desk, committee_chair, committee_member, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, finance_officer, garage_inspector, licence_issuer, licence_verification_officer, manufacturer_admin, manufacturer_user, officer, police_admin, police_countersigner, police_inspector, police_operator, police_viewer, report_viewer |
| `staff.manage_profiles` | administration | ACTION | Manage staff profiles | dscc_admin |
| `tags.block` | administration | ACTION | Block and unblock a tag | dscc_admin |
| `tags.manage_batches` | administration | ACTION | Manage chip batches | dscc_admin |
| `tags.manage_readers` | administration | ACTION | Manage UHF readers | dscc_admin, police_admin |
| `tags.verify` | administration | ACTION | Check a tag | collection_desk, cro, dscc_admin, police_admin, police_inspector |
| `tags.view` | administration | ACTION | Tags and chips | collection_desk, cro, dscc_admin, police_admin |
| `user.manage` | administration | ACTION | Manage users | dscc_admin, manufacturer_admin, police_admin |
| `user.reset_password` | administration | ACTION | Reset password | dscc_admin, manufacturer_admin, police_admin |
| `driver.apply_licence` | driving | ACTION | Apply for a driver licence | data_entry_operator, dscc_admin, officer |
| `driver.issue_card` | driving | ACTION | Issue driver card | dscc_admin, officer |
| `page.driving_exam` | driving | PAGE | Driving exam | auditor, dl_examiner, dscc_admin, officer |
| `settings.dscc.driving` | driving | ACTION | Driving licence settings | dscc_admin |
| `accident.manage` | enforcement | ACTION | Manage accidents | case_officer, dscc_admin, police_admin |
| `accident.record` | enforcement | ACTION | Record accident | case_officer, dscc_admin, officer, police_admin |
| `case.manage` | enforcement | ACTION | Manage cases | case_officer, dscc_admin, police_admin |
| `case.view` | enforcement | ACTION | View cases | cro, dscc_admin, officer, police_admin, police_inspector |
| `gps.view_live` | enforcement | ACTION | View live GPS | auditor, case_officer, cro, dscc_admin, police_admin |
| `gps.view_tracks` | enforcement | ACTION | View GPS tracks | case_officer, dscc_admin, police_admin |
| `page.enforcement` | enforcement | PAGE | Field & enforcement | auditor, case_officer, cro, dscc_admin, officer, police_admin, police_inspector |
| `page.watch` | enforcement | PAGE | Watch list | auditor, case_officer, dscc_admin, police_admin, police_inspector, police_viewer |
| `scan.perform` | enforcement | ACTION | Scan QR | case_officer, dscc_admin, police_admin, police_inspector |
| `settings.police.enforcement` | enforcement | ACTION | Police enforcement settings | police_admin |
| `violation.record` | enforcement | ACTION | Record violation | case_officer, dscc_admin, police_admin, police_inspector |
| `watch.manage` | enforcement | ACTION | Act on watch events | case_officer, dscc_admin, police_admin, police_inspector |
| `cycle.waive` | finance | ACTION | Waive fee cycle | dscc_admin, finance_officer |
| `finance.mushak_cancel` | finance | ACTION | Cancel a Mushak-6.3 | cro, dscc_admin, finance_officer |
| `finance.mushak_view` | finance | ACTION | View the Mushak-6.3 register | auditor, cro, dscc_admin, finance_officer |
| `finance.refund_decide` | finance | ACTION | Decide refunds | dscc_admin, finance_officer |
| `finance.tax_manage` | finance | ACTION | Manage VAT and tax | dscc_admin |
| `invoice.cancel` | finance | ACTION | Cancel invoice | dscc_admin, finance_officer |
| `invoice.create` | finance | ACTION | Create invoice | dscc_admin, finance_officer |
| `page.revenue` | finance | PAGE | Fees & revenue | auditor, collection_desk, data_entry_operator, dscc_admin, finance_officer, officer, police_admin, police_operator |
| `payment.record_counter` | finance | ACTION | Record counter payment | collection_desk, data_entry_operator, dscc_admin, finance_officer, officer, police_admin, police_operator |
| `payment.record_dscc` | finance | ACTION | Record DSCC payments | collection_desk, data_entry_operator, dscc_admin, finance_officer, officer |
| `payment.record_police` | finance | ACTION | Record treasury payments | dscc_admin, police_admin, police_operator |
| `payment.reverse` | finance | ACTION | Reverse payment | dscc_admin, finance_officer |
| `reconciliation.manage` | finance | ACTION | Manage reconciliation | dscc_admin, finance_officer |
| `settings.dscc.refund` | finance | ACTION | Refund settings | dscc_admin |
| `settings.fees_manage` | finance | ACTION | Manage fees | dscc_admin |
| `garage.manage` | garage | ACTION | Manage garages | dscc_admin, officer |
| `page.garages` | garage | PAGE | Garages & charging | auditor, dscc_admin, garage_inspector, officer |
| `settings.dscc.garage` | garage | ACTION | Garage settings | dscc_admin |
| `appointment.manage_places` | licensing | ACTION | Manage appointment places and slots | dscc_admin |
| `appointment.schedule` | licensing | ACTION | Schedule appointments | dl_examiner, dscc_admin, garage_inspector, officer |
| `checklist.fill` | licensing | ACTION | Fill checklists | committee_chair, committee_member, dl_examiner, dscc_admin, garage_inspector, officer |
| `checklist.manage_templates` | licensing | ACTION | Edit checklist templates | dscc_admin |
| `committee.decide` | licensing | ACTION | Record the committee decision | committee_chair, dscc_admin |
| `committee.manage` | licensing | ACTION | Form committees | dscc_admin |
| `committee.secretary` | licensing | ACTION | Member-secretary work | committee_chair, committee_member, dscc_admin |
| `committee.vote` | licensing | ACTION | Vote in a committee | committee_chair, committee_member, dscc_admin |
| `licence.cancel` | licensing | ACTION | Cancel a licence | cro, dscc_admin |
| `licence.reinstate` | licensing | ACTION | Reinstate a licence | cro, dscc_admin |
| `licence.suspend` | licensing | ACTION | Suspend a licence | cro, dscc_admin |
| `page.appointments` | licensing | PAGE | Appointments | auditor, committee_chair, committee_member, cro, dl_examiner, dscc_admin, garage_inspector, officer |
| `page.checklists` | licensing | PAGE | Checklists | auditor, committee_chair, committee_member, cro, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, officer |
| `page.committee` | licensing | PAGE | Committee work | auditor, committee_chair, committee_member, dscc_admin |
| `page.licences` | licensing | PAGE | Licences | auditor, cro, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, licence_issuer, licence_verification_officer |
| `settings.dscc.licence` | licensing | ACTION | Licence settings | dscc_admin |
| `settings.dscc.nid_limits` | licensing | ACTION | Per-NID limit settings | dscc_admin |
| `chassis.approve` | manufacturer | ACTION | Approve verified chassis | cro, dscc_admin |
| `chassis.import` | manufacturer | ACTION | Import chassis lists | dscc_admin |
| `chassis.manage` | manufacturer | ACTION | Manage chassis information | dscc_admin |
| `chassis.unfreeze` | manufacturer | ACTION | Unfreeze a chassis | cro, dscc_admin, officer |
| `chassis.verify` | manufacturer | ACTION | Verify submitted chassis | dscc_admin, officer |
| `chassis.view` | manufacturer | ACTION | View chassis information | auditor, collection_desk, cro, data_entry_operator, dscc_admin, officer, police_admin, police_operator, police_viewer |
| `manufacturer.apply` | manufacturer | ACTION | Apply for renewal, models and quota | dscc_admin, manufacturer_admin |
| `manufacturer.chassis_manage` | manufacturer | ACTION | Prepare and submit chassis | dscc_admin, manufacturer_admin, manufacturer_user |
| `manufacturer.issue_licence` | manufacturer | ACTION | Issue a manufacturer licence | dscc_admin, licence_issuer |
| `manufacturer.sales` | manufacturer | ACTION | Record chassis sales | dscc_admin, manufacturer_admin, manufacturer_user |
| `page.chassis_review` | manufacturer | PAGE | Chassis review | auditor, cro, dscc_admin, officer |
| `page.manufacturer` | manufacturer | PAGE | Manufacturer portal | auditor, dscc_admin, manufacturer_admin, manufacturer_user |
| `page.speedometers` | manufacturer | PAGE | BUET-approved speedometers | auditor, dscc_admin, licence_verification_officer |
| `settings.dscc.chassis` | manufacturer | ACTION | Chassis settings | dscc_admin |
| `settings.fleet_masters_manage` | manufacturer | ACTION | Manage fleet masters | dscc_admin |
| `speedometer.manage` | manufacturer | ACTION | Manage speedometers | dscc_admin |
| `tags.allocate` | manufacturer | ACTION | Issue chassis chips | cro, dscc_admin |
| `tags.install` | manufacturer | ACTION | Install chassis chips | dscc_admin, manufacturer_admin, manufacturer_user |
| `booking.manage` | police_fitness | ACTION | Manage bookings | dscc_admin, police_admin, police_inspector, police_operator |
| `division.manage` | police_fitness | ACTION | Manage divisions and places | dscc_admin, police_admin |
| `fitness.countersign` | police_fitness | ACTION | Countersign fitness | dscc_admin, police_admin, police_countersigner |
| `inspection.record` | police_fitness | ACTION | Record inspection | dscc_admin, police_admin, police_inspector |
| `page.fitness` | police_fitness | PAGE | Fitness inspections | auditor, dscc_admin, police_admin, police_countersigner, police_inspector, police_operator |
| `page.police_bookings` | police_fitness | PAGE | Inspection bookings | auditor, dscc_admin, police_admin, police_countersigner, police_inspector, police_operator |
| `page.police_dashboard` | police_fitness | PAGE | Police dashboard and map | auditor, dscc_admin, police_admin, police_countersigner, police_inspector, police_operator |
| `settings.police.assignment` | police_fitness | ACTION | Police task and booking settings | police_admin |
| `settings.police.countersign` | police_fitness | ACTION | Police countersign settings | police_admin |
| `settings.police.fitness` | police_fitness | ACTION | Police fitness settings | police_admin |
| `slot.manage` | police_fitness | ACTION | Publish slots | dscc_admin, police_admin, police_inspector, police_operator |
| `appeal.decide` | registration | ACTION | Decide appeals | cro, dscc_admin |
| `application.change_garage` | registration | ACTION | Change the garage of an application | dscc_admin, officer |
| `application.create_counter` | registration | ACTION | Create counter application | data_entry_operator, dscc_admin, officer |
| `application.edit_draft` | registration | ACTION | Edit draft application | data_entry_operator, dscc_admin, officer |
| `application.request_clarification` | registration | ACTION | Request clarification | dscc_admin, licence_verification_officer, officer |
| `application.return` | registration | ACTION | Return for correction | dscc_admin, licence_verification_officer, officer |
| `application.verify_documents` | registration | ACTION | Verify documents | dscc_admin, licence_verification_officer, officer |
| `application.view` | registration | ACTION | View application | collection_desk, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, licence_issuer, licence_verification_officer, officer |
| `application.withdraw` | registration | ACTION | Withdraw application | dscc_admin |
| `approval.act` | registration | ACTION | Act on approval tasks | collection_desk, cro, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, licence_issuer, licence_verification_officer, officer, police_admin, police_countersigner, police_inspector |
| `approval.escalate` | registration | ACTION | Escalate task | cro, dscc_admin |
| `approval.reassign` | registration | ACTION | Reassign task | dscc_admin |
| `approval.view_all` | registration | ACTION | View all approval tasks | cro, dscc_admin |
| `card.reprint_defect` | registration | ACTION | Re-print a defective card | (super_admin only) |
| `document.view` | registration | ACTION | View documents and photos | auditor, case_officer, collection_desk, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, finance_officer, garage_inspector, licence_issuer, licence_verification_officer, officer, police_admin, police_countersigner, police_inspector, police_operator, police_viewer, report_viewer |
| `form.mark_legacy_paid` | registration | ACTION | Mark a legacy paper form as paid | dscc_admin |
| `page.applications` | registration | PAGE | Applications | auditor, collection_desk, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, licence_issuer, licence_verification_officer, officer |
| `page.approvals` | registration | PAGE | My approvals | auditor, collection_desk, cro, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, licence_issuer, licence_verification_officer, officer, police_admin, police_countersigner, police_inspector |
| `page.drivers` | registration | PAGE | Driver profiles | auditor, data_entry_operator, dscc_admin, officer |
| `page.owners` | registration | PAGE | Owner profiles | auditor, collection_desk, data_entry_operator, dscc_admin, officer, police_admin, police_operator, police_viewer |
| `page.vehicles` | registration | PAGE | E-rickshaw profiles | auditor, case_officer, collection_desk, cro, data_entry_operator, dscc_admin, officer, police_admin, police_countersigner, police_inspector, police_operator, police_viewer |
| `person.create` | registration | ACTION | Create person | data_entry_operator, dscc_admin, officer |
| `person.edit` | registration | ACTION | Edit person | dscc_admin, officer |
| `person.nid_verify` | registration | ACTION | Check NID with the NID service | cro, data_entry_operator, dscc_admin, licence_verification_officer, officer |
| `person.verify_nid` | registration | ACTION | Verify NID | dscc_admin, officer |
| `profile.view_via_qr` | registration | ACTION | Open profiles from a QR code | case_officer, collection_desk, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, garage_inspector, licence_issuer, licence_verification_officer, officer, police_admin, police_countersigner, police_inspector, police_operator, police_viewer |
| `registration.approve_final` | registration | ACTION | Final approval | cro, dscc_admin |
| `registration.cancel` | registration | ACTION | Cancel registration | dscc_admin, officer |
| `registration.handover` | registration | ACTION | Hand over the documents | collection_desk, dscc_admin |
| `registration.issue_documents` | registration | ACTION | Issue documents | collection_desk, dscc_admin, officer |
| `registration.print_card` | registration | ACTION | Print registration card | collection_desk, dscc_admin, officer |
| `registration.print_plate` | registration | ACTION | Print plate | collection_desk, dscc_admin, officer |
| `registration.reject` | registration | ACTION | Reject registration | cro, dscc_admin |
| `registration.suspend` | registration | ACTION | Suspend registration | cro, dscc_admin |
| `registration.suspend_for_case` | registration | ACTION | Suspend registration for a case | cro, dscc_admin |
| `registration.transfer` | registration | ACTION | Transfer ownership | dscc_admin, officer |
| `settings.card_manage` | registration | ACTION | Manage the registration card | dscc_admin |
| `settings.dscc.citizen` | registration | ACTION | DSCC citizen visibility settings | dscc_admin |
| `settings.dscc.registration` | registration | ACTION | DSCC registration settings | dscc_admin |
| `settings.number_format_manage` | registration | ACTION | Manage the registration number format | dscc_admin |
| `settings.plate_manage` | registration | ACTION | Manage the licence plate layout | dscc_admin |
| `tags.plate_desk` | registration | ACTION | Smart plate desk | collection_desk, cro, dscc_admin |
| `vehicle.manage` | registration | ACTION | Manage vehicles | data_entry_operator, dscc_admin, officer |
| `page.dashboard` | reports | PAGE | Dashboard | auditor, case_officer, collection_desk, cro, data_entry_operator, dl_examiner, dl_issuing_officer, dscc_admin, finance_officer, garage_inspector, licence_issuer, licence_verification_officer, manufacturer_admin, manufacturer_user, officer, police_admin, police_countersigner, police_inspector, police_operator, police_viewer, report_viewer |
| `page.map` | reports | PAGE | Map view | auditor, case_officer, cro, dscc_admin, officer, police_admin, police_inspector, report_viewer |
| `page.reports` | reports | PAGE | Reports | auditor, case_officer, cro, dscc_admin, finance_officer, officer, police_admin, police_countersigner, police_inspector, report_viewer |
| `page.zone_dashboard` | reports | PAGE | Zone dashboard | auditor, case_officer, cro, dscc_admin, finance_officer, officer, police_admin, report_viewer |
| `report.export` | reports | REPORT | Export reports | auditor, case_officer, cro, dscc_admin, finance_officer, officer, police_admin, police_countersigner, police_inspector |
| `report.operations` | reports | REPORT | Operations reports | auditor, case_officer, cro, dscc_admin, finance_officer, officer, police_admin, police_countersigner, police_inspector, report_viewer |
| `report.revenue` | reports | REPORT | Revenue reports | auditor, dscc_admin, finance_officer |
| `report.schedule` | reports | REPORT | Schedule reports | auditor, dscc_admin, finance_officer |
| `ride.complaints` | ride | ACTION | Ride complaints | dscc_admin |
| `ride.manage_drivers` | ride | ACTION | Manage ride drivers | dscc_admin |
| `ride.manage_riders` | ride | ACTION | Block riders | dscc_admin |
| `ride.monitor` | ride | ACTION | Watch the live map | dscc_admin |
| `ride.reports` | ride | ACTION | Ride reports | dscc_admin |
| `ride.tariff.approve` | ride | ACTION | Approve the ride tariff | dscc_admin |
| `ride.tariff.edit` | ride | ACTION | Write the ride tariff | dscc_admin |
| `ride.view` | ride | ACTION | See the ride records | dscc_admin |
| `settings.dscc.ride` | ride | ACTION | E-rickshaw ride settings | dscc_admin |

<!-- END GENERATED: rbac -->

### Permissions and the API operations that need them (generated, X10.1)

<!-- BEGIN GENERATED: rbac_endpoints -->

152 permissions guard API operations. The others guard pages, menu items, fields or checks inside a service (no operation names them directly): `application.request_clarification`, `application.return`, `application.verify_documents`, `application.withdraw`, `approval.view_all`, `data.import`, `gps.manage_devices`, `gps.view_live`, `gps.view_tracks`, `intercc.manage`, `org.user_manage`, `page.audit`, `page.driving_exam`, `payment.record_dscc`, `payment.record_police`, `registration.approve_final`, `registration.cancel`, `registration.transfer`, `report.revenue`, `report.schedule`, `ride.complaints`, `ride.reports`, `scan.perform`, `settings.dscc.appearance`, `settings.dscc.citizen`, `settings.dscc.city`, `settings.dscc.driving`, `settings.dscc.garage`, `settings.dscc.licence`, `settings.dscc.nid_limits`, `settings.dscc.refund`, `settings.dscc.registration`, `settings.dscc.tags`, `settings.police.assignment`, `settings.police.countersign`, `settings.system`, `staff.edit_own_profile`.

| Permission | API operations |
| --- | --- |
| `accident.manage` | GET `/api/v1/enforcement/accidents/`<br>GET `/api/v1/enforcement/accidents/{pk}/`<br>POST `/api/v1/enforcement/accidents/{pk}/status/`<br>GET `/api/v1/enforcement/history/` |
| `accident.record` | GET `/api/v1/enforcement/accidents/`<br>POST `/api/v1/enforcement/accidents/`<br>GET `/api/v1/enforcement/accidents/options/`<br>POST `/api/v1/enforcement/accidents/search/`<br>POST `/api/v1/enforcement/accidents/vehicle-info/`<br>GET `/api/v1/enforcement/accidents/{pk}/`<br>POST `/api/v1/enforcement/accidents/{pk}/attach-files/`<br>GET `/api/v1/enforcement/history/` |
| `appeal.decide` | GET `/api/v1/workflow/appeals/`<br>GET `/api/v1/workflow/appeals/{pk}/`<br>POST `/api/v1/workflow/appeals/{pk}/decide/`<br>GET `/api/v1/workflow/appeals/{pk}/letter/` |
| `appearance.manage` | GET `/api/v1/core/appearance/themes/`<br>PUT `/api/v1/core/appearance/themes/{style}/draft/`<br>GET `/api/v1/core/appearance/themes/{style}/history/`<br>POST `/api/v1/core/appearance/themes/{style}/restore/` |
| `appearance.publish` | POST `/api/v1/core/appearance/themes/{style}/publish/` |
| `application.change_garage` | GET `/api/v1/workflow/applications/{pk}/garage-options/`<br>POST `/api/v1/workflow/applications/{pk}/garage/` |
| `application.create_counter` | GET `/api/v1/driving/counter/applications/`<br>POST `/api/v1/driving/counter/applications/`<br>POST `/api/v1/driving/counter/applications/{pk}/documents/`<br>POST `/api/v1/driving/counter/applications/{pk}/submit/`<br>POST `/api/v1/fleet/registrations/{pk}/service-requests/`<br>GET `/api/v1/garage/counter/applications/`<br>POST `/api/v1/garage/counter/applications/`<br>POST `/api/v1/garage/counter/applications/{pk}/documents/`<br>POST `/api/v1/garage/counter/applications/{pk}/form/`<br>POST `/api/v1/garage/counter/applications/{pk}/submit/`<br>GET `/api/v1/ride/admin/vehicles/{pk}/drivers/`<br>POST `/api/v1/ride/admin/vehicles/{pk}/drivers/`<br>POST `/api/v1/workflow/applications/{pk}/appeal/`<br>POST `/api/v1/workflow/applications/{pk}/clarifications/{cid}/answer/`<br>POST `/api/v1/workflow/applications/{pk}/documents/`<br>POST `/api/v1/workflow/applications/{pk}/resubmit/`<br>GET `/api/v1/workflow/drafts/`<br>POST `/api/v1/workflow/drafts/`<br>GET `/api/v1/workflow/drafts/{pk}/`<br>PUT `/api/v1/workflow/drafts/{pk}/basic/`<br>PUT `/api/v1/workflow/drafts/{pk}/steps/{step}/`<br>POST `/api/v1/workflow/drafts/{pk}/submit/`<br>POST `/api/v1/workflow/drafts/{pk}/withdraw/`<br>GET `/api/v1/workflow/wizard/chassis/`<br>GET `/api/v1/workflow/wizard/garages/`<br>GET `/api/v1/workflow/wizard/models/`<br>GET `/api/v1/workflow/wizard/vehicles/`<br>GET `/api/v1/workflow/wizard/wards/`<br>GET `/api/v1/workflow/wizard/zones/` |
| `application.edit_draft` | GET `/api/v1/workflow/drafts/`<br>GET `/api/v1/workflow/drafts/{pk}/`<br>PUT `/api/v1/workflow/drafts/{pk}/basic/`<br>PUT `/api/v1/workflow/drafts/{pk}/steps/{step}/`<br>POST `/api/v1/workflow/drafts/{pk}/submit/`<br>POST `/api/v1/workflow/drafts/{pk}/withdraw/` |
| `application.view` | GET `/api/v1/workflow/applications/`<br>GET `/api/v1/workflow/applications/{pk}/`<br>GET `/api/v1/workflow/applications/{pk}/form1/`<br>GET `/api/v1/workflow/applications/{pk}/rejection-letter/`<br>GET `/api/v1/workflow/applications/{pk}/timeline/`<br>GET `/api/v1/workflow/applications/{pk}/tracker/`<br>GET `/api/v1/workflow/applications/{pk}/workflow/` |
| `appointment.manage_places` | GET `/api/v1/licensing/appointment-places/`<br>POST `/api/v1/licensing/appointment-places/`<br>PATCH `/api/v1/licensing/appointment-places/{pk}/`<br>GET `/api/v1/licensing/appointment-slots/`<br>POST `/api/v1/licensing/appointment-slots/bulk/`<br>POST `/api/v1/licensing/appointment-slots/{pk}/close/`<br>POST `/api/v1/licensing/appointment-slots/{pk}/reopen/` |
| `appointment.schedule` | GET `/api/v1/driving/exam/applications/`<br>GET `/api/v1/driving/exam/applications/{pk}/`<br>POST `/api/v1/driving/exam/applications/{pk}/book/`<br>POST `/api/v1/driving/exam/applications/{pk}/cancel/`<br>GET `/api/v1/licensing/applications/{pk}/options/`<br>GET `/api/v1/licensing/appointment-officers/`<br>GET `/api/v1/licensing/appointment-places/`<br>GET `/api/v1/licensing/appointment-slots/`<br>GET `/api/v1/licensing/appointments/`<br>POST `/api/v1/licensing/appointments/`<br>GET `/api/v1/licensing/appointments/{pk}/`<br>POST `/api/v1/licensing/appointments/{pk}/cancel/`<br>POST `/api/v1/licensing/appointments/{pk}/outcome/`<br>POST `/api/v1/licensing/appointments/{pk}/reschedule/` |
| `approval.act` | POST `/api/v1/workflow/applications/{pk}/documents/{doc_id}/verify/`<br>POST `/api/v1/workflow/applications/{pk}/recheck/`<br>POST `/api/v1/workflow/applications/{pk}/registration-area/`<br>POST `/api/v1/workflow/applications/{pk}/verify-link/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/approve/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/claim/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/clarify/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/reject/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/release/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/return/` |
| `approval.escalate` | POST `/api/v1/workflow/approval-tasks/{pk}/escalate/`<br>GET `/api/v1/workflow/approval-tasks/{pk}/escalation-targets/` |
| `approval.reassign` | GET `/api/v1/workflow/approval-tasks/{pk}/reassign-targets/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/reassign/` |
| `assistant.use` | POST `/api/v1/assistant/officer/message/` |
| `assistant.view_log` | GET `/api/v1/assistant/unanswered/` |
| `audit.view` | GET `/api/v1/core/audit-logs/`<br>GET `/api/v1/core/audit-logs/{pk}/`<br>GET `/api/v1/iam/login-events/` |
| `booking.manage` | POST `/api/v1/police/bookings/{pk}/cancel/`<br>POST `/api/v1/police/bookings/{pk}/claim/`<br>POST `/api/v1/police/bookings/{pk}/confirm/`<br>POST `/api/v1/police/bookings/{pk}/no-show/`<br>POST `/api/v1/police/bookings/{pk}/reschedule/` |
| `card.reprint_defect` | POST `/api/v1/fleet/registrations/{pk}/card-reprint-defect/` |
| `case.manage` | GET `/api/v1/enforcement/cases/`<br>GET `/api/v1/enforcement/cases/{pk}/`<br>POST `/api/v1/enforcement/cases/{pk}/forward-to-court/`<br>POST `/api/v1/enforcement/cases/{pk}/settle/`<br>POST `/api/v1/enforcement/cases/{pk}/withdraw/`<br>GET `/api/v1/enforcement/evidence/`<br>GET `/api/v1/enforcement/evidence/{pk}/`<br>GET `/api/v1/enforcement/history/`<br>GET `/api/v1/mobile/cases/`<br>GET `/api/v1/mobile/cases/{pk}/`<br>GET `/api/v1/mobile/dashboard/`<br>GET `/api/v1/mobile/files/{pk}/` |
| `case.view` | GET `/api/v1/enforcement/accidents/`<br>GET `/api/v1/enforcement/accidents/{pk}/`<br>GET `/api/v1/enforcement/cases/`<br>GET `/api/v1/enforcement/cases/{pk}/`<br>GET `/api/v1/enforcement/evidence/`<br>GET `/api/v1/enforcement/evidence/{pk}/`<br>GET `/api/v1/enforcement/history/`<br>GET `/api/v1/mobile/cases/`<br>GET `/api/v1/mobile/cases/{pk}/`<br>GET `/api/v1/mobile/dashboard/`<br>GET `/api/v1/mobile/files/{pk}/` |
| `chassis.approve` | POST `/api/v1/fleet/chassis-review/decide/` |
| `chassis.import` | GET `/api/v1/fleet/chassis/batches/`<br>POST `/api/v1/fleet/chassis/batches/{batch_id}/rollback/`<br>POST `/api/v1/fleet/chassis/import/` |
| `chassis.manage` | GET `/api/v1/fleet/chassis-policy/`<br>POST `/api/v1/fleet/chassis/`<br>PATCH `/api/v1/fleet/chassis/{pk}/`<br>DELETE `/api/v1/fleet/chassis/{pk}/`<br>POST `/api/v1/fleet/chassis/{pk}/block/`<br>POST `/api/v1/fleet/chassis/{pk}/photos/`<br>POST `/api/v1/fleet/chassis/{pk}/unblock/`<br>GET `/api/v1/fleet/manufacturers/`<br>GET `/api/v1/fleet/models/` |
| `chassis.unfreeze` | POST `/api/v1/fleet/chassis/{pk}/unfreeze/` |
| `chassis.verify` | POST `/api/v1/fleet/chassis-review/verify/` |
| `chassis.view` | GET `/api/v1/fleet/chassis-policy/`<br>GET `/api/v1/fleet/chassis/`<br>GET `/api/v1/fleet/chassis/settings/`<br>PATCH `/api/v1/fleet/chassis/settings/`<br>GET `/api/v1/fleet/chassis/template/`<br>GET `/api/v1/fleet/chassis/{pk}/` |
| `checklist.fill` | GET `/api/v1/driving/exam/applications/`<br>GET `/api/v1/driving/exam/applications/{pk}/`<br>POST `/api/v1/driving/exam/applications/{pk}/absence/`<br>POST `/api/v1/driving/exam/applications/{pk}/attempt/`<br>GET `/api/v1/licensing/applications/{pk}/options/`<br>GET `/api/v1/licensing/checklist-runs/`<br>POST `/api/v1/licensing/checklist-runs/`<br>GET `/api/v1/licensing/checklist-runs/{pk}/`<br>PUT `/api/v1/licensing/checklist-runs/{pk}/answers/`<br>GET `/api/v1/licensing/checklist-runs/{pk}/pdf/`<br>POST `/api/v1/licensing/checklist-runs/{pk}/sign/`<br>GET `/api/v1/licensing/checklist-templates/`<br>GET `/api/v1/licensing/checklist-templates/{pk}/` |
| `checklist.manage_templates` | GET `/api/v1/licensing/checklist-templates/`<br>POST `/api/v1/licensing/checklist-templates/`<br>GET `/api/v1/licensing/checklist-templates/{pk}/` |
| `citizen_account.edit_login` | POST `/api/v1/iam/citizen-accounts/{pk}/edit-login/` |
| `citizen_account.edit_profile` | POST `/api/v1/iam/citizen-accounts/{pk}/edit-profile/` |
| `citizen_account.lock` | POST `/api/v1/iam/citizen-accounts/{pk}/lock/`<br>POST `/api/v1/iam/citizen-accounts/{pk}/unlock/` |
| `citizen_account.logout` | POST `/api/v1/iam/citizen-accounts/{pk}/logout/` |
| `citizen_account.relink` | POST `/api/v1/iam/citizen-accounts/{pk}/relink/` |
| `citizen_account.reset_password` | POST `/api/v1/iam/citizen-accounts/{pk}/reset-link/` |
| `citizen_account.set_password` | POST `/api/v1/iam/citizen-accounts/{pk}/temporary-password/` |
| `committee.decide` | POST `/api/v1/licensing/committee-rounds/{pk}/decide/` |
| `committee.manage` | GET `/api/v1/licensing/committee-candidates/`<br>GET `/api/v1/licensing/committees/`<br>POST `/api/v1/licensing/committees/`<br>PATCH `/api/v1/licensing/committees/{pk}/`<br>POST `/api/v1/licensing/committees/{pk}/members/`<br>POST `/api/v1/licensing/committees/{pk}/members/{seat}/end/` |
| `committee.secretary` | POST `/api/v1/licensing/committee-rounds/{pk}/attachments/`<br>POST `/api/v1/licensing/committee-rounds/{pk}/close/`<br>POST `/api/v1/licensing/committee-rounds/{pk}/visit-outcome/`<br>POST `/api/v1/licensing/committee-rounds/{pk}/visit/` |
| `committee.vote` | POST `/api/v1/licensing/committee-rounds/{pk}/vote/` |
| `cycle.waive` | POST `/api/v1/compliance/annual-cycles/{pk}/waive/` |
| `division.manage` | GET `/api/v1/police/divisions/`<br>POST `/api/v1/police/divisions/`<br>POST `/api/v1/police/divisions/route/{application_id}/`<br>GET `/api/v1/police/divisions/ward-map/`<br>PUT `/api/v1/police/divisions/ward-map/{ward_id}/`<br>GET `/api/v1/police/divisions/{pk}/`<br>PUT `/api/v1/police/divisions/{pk}/`<br>PATCH `/api/v1/police/divisions/{pk}/`<br>GET `/api/v1/police/places/`<br>POST `/api/v1/police/places/`<br>PUT `/api/v1/police/places/{pk}/`<br>PATCH `/api/v1/police/places/{pk}/` |
| `document.view` | GET `/api/v1/mobile/files/{pk}/` |
| `driver.apply_licence` | POST `/api/v1/person/drivers/{pk}/apply-licence/` |
| `driver.issue_card` | POST `/api/v1/person/drivers/{pk}/issue-card/` |
| `file.upload` | POST `/api/v1/core/files/` |
| `finance.mushak_cancel` | POST `/api/v1/finance/mushak/{pk}/cancel/`<br>POST `/api/v1/finance/mushak/{pk}/regenerate/` |
| `finance.mushak_view` | GET `/api/v1/finance/mushak-settings/`<br>GET `/api/v1/finance/mushak/`<br>GET `/api/v1/finance/mushak/export/`<br>GET `/api/v1/finance/mushak/{pk}/`<br>GET `/api/v1/finance/mushak/{pk}/pdf/`<br>GET `/api/v1/finance/vat-summary/` |
| `finance.refund_decide` | POST `/api/v1/finance/refunds/{pk}/decide/` |
| `finance.tax_manage` | PUT `/api/v1/finance/mushak-settings/`<br>POST `/api/v1/finance/tax/`<br>DELETE `/api/v1/finance/tax/versions/{pk}/` |
| `fitness.countersign` | POST `/api/v1/compliance/certificates/{pk}/countersign/`<br>POST `/api/v1/compliance/certificates/{pk}/refuse/`<br>POST `/api/v1/compliance/certificates/{pk}/revoke/`<br>POST `/api/v1/workflow/approval-tasks/{pk}/countersign/` |
| `form.mark_legacy_paid` | GET `/api/v1/reports/forms-outside-system/`<br>POST `/api/v1/workflow/drafts/legacy/` |
| `garage.manage` | POST `/api/v1/geo/charging-points/`<br>PATCH `/api/v1/geo/charging-points/{pk}/`<br>POST `/api/v1/geo/charging-points/{pk}/status/`<br>POST `/api/v1/geo/garages/`<br>PATCH `/api/v1/geo/garages/{pk}/`<br>POST `/api/v1/geo/garages/{pk}/status/`<br>POST `/api/v1/geo/parking-areas/`<br>PATCH `/api/v1/geo/parking-areas/{pk}/`<br>POST `/api/v1/geo/parking-areas/{pk}/status/` |
| `geo.area_add_unlisted` | GET `/api/v1/geo/areas/unlisted/`<br>POST `/api/v1/geo/areas/unlisted/{pk}/add/`<br>POST `/api/v1/geo/areas/unlisted/{pk}/dismiss/` |
| `geo.area_manage` | POST `/api/v1/geo/areas/`<br>GET `/api/v1/geo/areas/batches/`<br>POST `/api/v1/geo/areas/batches/{batch_id}/rollback/`<br>POST `/api/v1/geo/areas/import/`<br>GET `/api/v1/geo/areas/unlisted/`<br>POST `/api/v1/geo/areas/unlisted/{pk}/add/`<br>POST `/api/v1/geo/areas/unlisted/{pk}/dismiss/`<br>PUT `/api/v1/geo/areas/{pk}/`<br>PATCH `/api/v1/geo/areas/{pk}/`<br>POST `/api/v1/geo/wards/{pk}/areas/bulk-text/`<br>GET `/api/v1/geo/wards/{pk}/areas/text/` |
| `homepage.manage` | PATCH `/api/v1/homepage/blocks/{block_id}/`<br>DELETE `/api/v1/homepage/blocks/{block_id}/`<br>POST `/api/v1/homepage/media/`<br>PATCH `/api/v1/homepage/media/{media_id}/`<br>DELETE `/api/v1/homepage/media/{media_id}/`<br>POST `/api/v1/homepage/notices/`<br>PATCH `/api/v1/homepage/notices/{notice_id}/`<br>DELETE `/api/v1/homepage/notices/{notice_id}/`<br>GET `/api/v1/homepage/overview/`<br>POST `/api/v1/homepage/pages/`<br>POST `/api/v1/homepage/pages/reorder/`<br>PATCH `/api/v1/homepage/pages/{page_id}/`<br>DELETE `/api/v1/homepage/pages/{page_id}/`<br>POST `/api/v1/homepage/pages/{page_id}/blocks/`<br>POST `/api/v1/homepage/pages/{page_id}/blocks/reorder/`<br>POST `/api/v1/homepage/preview/`<br>PUT `/api/v1/homepage/site/`<br>GET `/api/v1/homepage/versions/` |
| `homepage.publish` | POST `/api/v1/homepage/restore/`<br>POST `/api/v1/homepage/versions/` |
| `inspection.record` | GET `/api/v1/compliance/checklists/`<br>GET `/api/v1/compliance/checklists/centres/`<br>GET `/api/v1/compliance/checklists/{pk}/`<br>POST `/api/v1/compliance/inspections/`<br>POST `/api/v1/compliance/inspections/{pk}/chip-check/`<br>POST `/api/v1/compliance/inspections/{pk}/complete/`<br>POST `/api/v1/compliance/inspections/{pk}/reinspect/`<br>PUT `/api/v1/compliance/inspections/{pk}/results/`<br>PUT `/api/v1/compliance/inspections/{pk}/verification/`<br>POST `/api/v1/finance/invoices/{pk}/mock-pay/` |
| `invoice.cancel` | POST `/api/v1/finance/invoices/{pk}/cancel/` |
| `invoice.create` | POST `/api/v1/finance/invoices/`<br>POST `/api/v1/finance/quote/` |
| `licence.cancel` | POST `/api/v1/licensing/licences/{pk}/cancel/` |
| `licence.reinstate` | POST `/api/v1/licensing/licences/{pk}/reinstate/` |
| `licence.suspend` | POST `/api/v1/licensing/licences/{pk}/suspend/` |
| `manufacturer.apply` | POST `/api/v1/manufacturing/portal/applications/`<br>POST `/api/v1/manufacturing/portal/applications/{pk}/documents/`<br>PUT `/api/v1/manufacturing/portal/applications/{pk}/form/`<br>POST `/api/v1/manufacturing/portal/applications/{pk}/pay/`<br>POST `/api/v1/manufacturing/portal/applications/{pk}/submit/`<br>POST `/api/v1/manufacturing/portal/applications/{pk}/withdraw/` |
| `manufacturer.chassis_manage` | POST `/api/v1/fleet/portal/batches/import/`<br>POST `/api/v1/fleet/portal/chassis/`<br>POST `/api/v1/fleet/portal/chassis/submit/`<br>PATCH `/api/v1/fleet/portal/chassis/{pk}/`<br>DELETE `/api/v1/fleet/portal/chassis/{pk}/`<br>POST `/api/v1/fleet/portal/chassis/{pk}/photos/` |
| `manufacturer.issue_licence` | GET `/api/v1/manufacturing/applications/{pk}/issue/`<br>POST `/api/v1/manufacturing/applications/{pk}/issue/` |
| `manufacturer.sales` | POST `/api/v1/fleet/portal/chassis/{pk}/sale-code/`<br>GET `/api/v1/fleet/portal/chassis/{pk}/sale-invoice/`<br>POST `/api/v1/fleet/portal/chassis/{pk}/sale/` |
| `notification.log_view` | GET `/api/v1/notify/dev/sms-outbox/`<br>GET `/api/v1/notify/messages/`<br>GET `/api/v1/notify/messages/{pk}/`<br>POST `/api/v1/notify/messages/{pk}/resend/`<br>GET `/api/v1/notify/meta/` |
| `notification.manage` | GET `/api/v1/notify/matrix/`<br>PUT `/api/v1/notify/matrix/cell/` |
| `notification.sms_log_view` | GET `/api/v1/notify/sms-messages/`<br>GET `/api/v1/notify/sms-messages/{pk}/` |
| `notification.templates_manage` | GET `/api/v1/notify/event-rules/`<br>POST `/api/v1/notify/event-rules/`<br>GET `/api/v1/notify/event-rules/{pk}/`<br>PUT `/api/v1/notify/event-rules/{pk}/`<br>PATCH `/api/v1/notify/event-rules/{pk}/`<br>GET `/api/v1/notify/meta/`<br>GET `/api/v1/notify/templates/`<br>POST `/api/v1/notify/templates/`<br>POST `/api/v1/notify/templates/preview/`<br>GET `/api/v1/notify/templates/{pk}/`<br>PUT `/api/v1/notify/templates/{pk}/`<br>PATCH `/api/v1/notify/templates/{pk}/` |
| `org.manage` | POST `/api/v1/iam/organisations/`<br>PUT `/api/v1/iam/organisations/{pk}/`<br>PATCH `/api/v1/iam/organisations/{pk}/` |
| `page.applications` | GET `/api/v1/driving/applications/{pk}/permit/`<br>GET `/api/v1/driving/options/`<br>GET `/api/v1/driving/verification/{pk}/`<br>GET `/api/v1/garage/options/`<br>GET `/api/v1/garage/site-visit/applications/`<br>GET `/api/v1/garage/verification/{pk}/`<br>GET `/api/v1/licensing/committee-rounds/`<br>GET `/api/v1/licensing/committee-rounds/{pk}/`<br>GET `/api/v1/licensing/committee-rounds/{pk}/minutes/`<br>GET `/api/v1/search/`<br>GET `/api/v1/workflow/applications/`<br>GET `/api/v1/workflow/applications/{pk}/`<br>GET `/api/v1/workflow/applications/{pk}/form1/`<br>GET `/api/v1/workflow/applications/{pk}/rejection-letter/`<br>GET `/api/v1/workflow/applications/{pk}/timeline/`<br>GET `/api/v1/workflow/applications/{pk}/tracker/`<br>GET `/api/v1/workflow/applications/{pk}/workflow/`<br>GET `/api/v1/workflow/licence-applications/{pk}/` |
| `page.appointments` | GET `/api/v1/licensing/applications/{pk}/options/`<br>GET `/api/v1/licensing/appointment-places/`<br>GET `/api/v1/licensing/appointment-slots/`<br>GET `/api/v1/licensing/appointments/`<br>GET `/api/v1/licensing/appointments/{pk}/` |
| `page.approvals` | GET `/api/v1/mobile/tasks/`<br>GET `/api/v1/workflow/applications/{pk}/`<br>GET `/api/v1/workflow/applications/{pk}/form1/`<br>GET `/api/v1/workflow/applications/{pk}/rejection-letter/`<br>GET `/api/v1/workflow/applications/{pk}/timeline/`<br>GET `/api/v1/workflow/applications/{pk}/tracker/`<br>GET `/api/v1/workflow/applications/{pk}/workflow/`<br>GET `/api/v1/workflow/approval-tasks/`<br>GET `/api/v1/workflow/approval-tasks/counts/`<br>GET `/api/v1/workflow/approval-tasks/{pk}/`<br>GET `/api/v1/workflow/licence-applications/{pk}/` |
| `page.chassis_review` | GET `/api/v1/fleet/chassis-review/`<br>GET `/api/v1/fleet/chassis-review/batches/` |
| `page.checklists` | GET `/api/v1/driving/exam/applications/`<br>GET `/api/v1/driving/exam/applications/{pk}/`<br>GET `/api/v1/licensing/applications/{pk}/options/`<br>GET `/api/v1/licensing/checklist-runs/`<br>GET `/api/v1/licensing/checklist-runs/{pk}/`<br>GET `/api/v1/licensing/checklist-runs/{pk}/pdf/`<br>GET `/api/v1/licensing/checklist-templates/`<br>GET `/api/v1/licensing/checklist-templates/{pk}/` |
| `page.citizen_accounts` | GET `/api/v1/iam/citizen-accounts/`<br>GET `/api/v1/iam/citizen-accounts/export/`<br>POST `/api/v1/iam/citizen-accounts/search/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/applications/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/cases/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/history/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/invoices/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/licences/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/messages/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/payments/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/sms/`<br>GET `/api/v1/iam/citizen-accounts/{pk}/vehicles/` |
| `page.committee` | GET `/api/v1/licensing/committee-rounds/`<br>GET `/api/v1/licensing/committee-rounds/{pk}/`<br>GET `/api/v1/licensing/committee-rounds/{pk}/minutes/` |
| `page.dashboard` | GET `/api/v1/geo/op-zones/`<br>GET `/api/v1/geo/op-zones/geojson/`<br>GET `/api/v1/geo/wards/`<br>GET `/api/v1/reports/activity/`<br>GET `/api/v1/reports/datasets/`<br>GET `/api/v1/reports/drilldown/{kpi}/`<br>GET `/api/v1/reports/fixed/revenue-by-payee/`<br>GET `/api/v1/reports/kpis/`<br>GET `/api/v1/reports/map-summary/`<br>GET `/api/v1/reports/pipeline/`<br>GET `/api/v1/reports/questions/`<br>GET `/api/v1/reports/saved/`<br>POST `/api/v1/reports/saved/`<br>GET `/api/v1/reports/saved/{pk}/`<br>PATCH `/api/v1/reports/saved/{pk}/`<br>DELETE `/api/v1/reports/saved/{pk}/`<br>POST `/api/v1/reports/saved/{pk}/run/`<br>POST `/api/v1/reports/saved/{pk}/share/`<br>GET `/api/v1/reports/trends/` |
| `page.drivers` | GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/`<br>POST `/api/v1/mobile/search/`<br>GET `/api/v1/person/drivers/`<br>GET `/api/v1/person/drivers/{pk}/card-pdf/`<br>GET `/api/v1/person/drivers/{pk}/licence-pdf/`<br>GET `/api/v1/person/drivers/{pk}/summary/`<br>GET `/api/v1/person/persons/`<br>POST `/api/v1/person/persons/lookup/`<br>POST `/api/v1/person/persons/similar/`<br>GET `/api/v1/person/persons/{pk}/`<br>GET `/api/v1/person/persons/{pk}/documents/`<br>GET `/api/v1/person/persons/{pk}/nid-checks/`<br>GET `/api/v1/person/persons/{pk}/timeline/`<br>GET `/api/v1/person/persons/{pk}/training/`<br>GET `/api/v1/search/`<br>POST `/api/v1/search/` |
| `page.enforcement` | GET `/api/v1/enforcement/offence-types/`<br>GET `/api/v1/enforcement/offence-types/{pk}/`<br>GET `/api/v1/fleet/vehicles/{pk}/profile/`<br>GET `/api/v1/fleet/vehicles/{pk}/timeline/`<br>GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/` |
| `page.fitness` | GET `/api/v1/compliance/certificates/`<br>GET `/api/v1/compliance/certificates/{pk}/`<br>GET `/api/v1/compliance/certificates/{pk}/pdf/`<br>GET `/api/v1/compliance/checklists/`<br>GET `/api/v1/compliance/checklists/centres/`<br>GET `/api/v1/compliance/checklists/{pk}/`<br>GET `/api/v1/compliance/inspections/`<br>GET `/api/v1/compliance/inspections/{pk}/`<br>GET `/api/v1/compliance/inspections/{pk}/context/`<br>GET `/api/v1/compliance/inspections/{pk}/defect-notice/`<br>GET `/api/v1/fleet/vehicles/{pk}/profile/`<br>GET `/api/v1/fleet/vehicles/{pk}/timeline/`<br>GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/` |
| `page.garages` | GET `/api/v1/geo/charging-points/`<br>GET `/api/v1/geo/charging-points/geojson/`<br>GET `/api/v1/geo/charging-points/{pk}/`<br>GET `/api/v1/geo/garages/`<br>GET `/api/v1/geo/garages/geojson/`<br>GET `/api/v1/geo/garages/{pk}/`<br>GET `/api/v1/geo/garages/{pk}/vehicles/`<br>GET `/api/v1/geo/parking-areas/`<br>GET `/api/v1/geo/parking-areas/geojson/`<br>GET `/api/v1/geo/parking-areas/{pk}/` |
| `page.licences` | GET `/api/v1/geo/wards/`<br>GET `/api/v1/licensing/licences/`<br>GET `/api/v1/licensing/licences/{pk}/`<br>GET `/api/v1/licensing/licences/{pk}/pdf/`<br>GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/`<br>POST `/api/v1/mobile/search/` |
| `page.manufacturer` | GET `/api/v1/fleet/portal/batches/`<br>GET `/api/v1/fleet/portal/batches/{pk}/`<br>GET `/api/v1/fleet/portal/chassis/`<br>GET `/api/v1/fleet/portal/chassis/{pk}/`<br>GET `/api/v1/fleet/portal/me/`<br>GET `/api/v1/fleet/portal/models/`<br>GET `/api/v1/fleet/portal/template/`<br>GET `/api/v1/manufacturing/portal/applications/options/`<br>GET `/api/v1/manufacturing/portal/applications/overview/`<br>GET `/api/v1/manufacturing/portal/applications/pay-channels/`<br>GET `/api/v1/manufacturing/portal/applications/{pk}/`<br>GET `/api/v1/reports/fixed/chassis-registrations/`<br>GET `/api/v1/reports/fixed/manufacturer-production/` |
| `page.map` | GET `/api/v1/geo/admin-zones/`<br>GET `/api/v1/geo/admin-zones/geojson/`<br>GET `/api/v1/geo/admin-zones/{pk}/`<br>GET `/api/v1/geo/areas/`<br>GET `/api/v1/geo/areas/geojson/`<br>GET `/api/v1/geo/areas/template/`<br>GET `/api/v1/geo/areas/{pk}/`<br>GET `/api/v1/geo/charging-points/`<br>GET `/api/v1/geo/charging-points/geojson/`<br>GET `/api/v1/geo/charging-points/{pk}/`<br>GET `/api/v1/geo/garages/`<br>GET `/api/v1/geo/garages/geojson/`<br>GET `/api/v1/geo/garages/{pk}/`<br>GET `/api/v1/geo/garages/{pk}/vehicles/`<br>GET `/api/v1/geo/op-zones/`<br>GET `/api/v1/geo/op-zones/geojson/`<br>GET `/api/v1/geo/op-zones/{pk}/`<br>GET `/api/v1/geo/parking-areas/`<br>GET `/api/v1/geo/parking-areas/geojson/`<br>GET `/api/v1/geo/parking-areas/{pk}/`<br>GET `/api/v1/geo/restricted-roads/`<br>GET `/api/v1/geo/restricted-roads/geojson/`<br>GET `/api/v1/geo/restricted-roads/{pk}/`<br>GET `/api/v1/geo/routes/`<br>GET `/api/v1/geo/routes/geojson/`<br>GET `/api/v1/geo/routes/{pk}/`<br>GET `/api/v1/geo/slow-areas/`<br>GET `/api/v1/geo/slow-areas/geojson/`<br>GET `/api/v1/geo/slow-areas/{pk}/`<br>GET `/api/v1/geo/wards/`<br>GET `/api/v1/geo/wards/geojson/`<br>GET `/api/v1/geo/wards/{pk}/`<br>GET `/api/v1/reports/map/heat/`<br>GET `/api/v1/reports/map/locate/`<br>GET `/api/v1/reports/map/scans/` |
| `page.owners` | GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/`<br>POST `/api/v1/mobile/search/`<br>GET `/api/v1/person/owners/`<br>GET `/api/v1/person/owners/{pk}/summary/`<br>GET `/api/v1/person/persons/`<br>POST `/api/v1/person/persons/lookup/`<br>POST `/api/v1/person/persons/similar/`<br>GET `/api/v1/person/persons/{pk}/`<br>GET `/api/v1/person/persons/{pk}/documents/`<br>GET `/api/v1/person/persons/{pk}/nid-checks/`<br>GET `/api/v1/person/persons/{pk}/timeline/`<br>GET `/api/v1/person/persons/{pk}/training/`<br>GET `/api/v1/search/`<br>POST `/api/v1/search/` |
| `page.police_bookings` | GET `/api/v1/police/bookings/`<br>GET `/api/v1/police/bookings/{pk}/`<br>GET `/api/v1/police/divisions/`<br>GET `/api/v1/police/divisions/ward-map/`<br>GET `/api/v1/police/divisions/{pk}/`<br>GET `/api/v1/police/places/`<br>GET `/api/v1/police/slots/` |
| `page.police_dashboard` | GET `/api/v1/police/dashboard/`<br>GET `/api/v1/police/map/` |
| `page.reports` | GET `/api/v1/reports/datasets/`<br>GET `/api/v1/reports/fixed/reports/`<br>GET `/api/v1/reports/fixed/reports/{key}/`<br>GET `/api/v1/reports/saved/`<br>POST `/api/v1/reports/saved/`<br>GET `/api/v1/reports/saved/{pk}/`<br>PATCH `/api/v1/reports/saved/{pk}/`<br>DELETE `/api/v1/reports/saved/{pk}/`<br>POST `/api/v1/reports/saved/{pk}/run/`<br>POST `/api/v1/reports/saved/{pk}/share/` |
| `page.revenue` | GET `/api/v1/compliance/dues/`<br>GET `/api/v1/compliance/dues/summary/`<br>GET `/api/v1/finance/channels/`<br>GET `/api/v1/finance/fees/quote/`<br>GET `/api/v1/finance/invoices/`<br>POST `/api/v1/finance/invoices/search/`<br>GET `/api/v1/finance/invoices/{pk}/`<br>GET `/api/v1/finance/invoices/{pk}/pdf/`<br>GET `/api/v1/finance/payees/`<br>GET `/api/v1/finance/payments/`<br>GET `/api/v1/finance/payments/{pk}/`<br>POST `/api/v1/finance/quote/`<br>GET `/api/v1/finance/receipts/{pk}/pdf/`<br>GET `/api/v1/finance/refunds/` |
| `page.roles` | GET `/api/v1/iam/organisations/`<br>GET `/api/v1/iam/organisations/{pk}/`<br>GET `/api/v1/iam/permissions/`<br>GET `/api/v1/iam/roles/`<br>GET `/api/v1/iam/roles/{pk}/`<br>GET `/api/v1/iam/roles/{pk}/permissions/` |
| `page.settings` | GET `/api/v1/core/calendar/`<br>GET `/api/v1/core/calendar/working-days/`<br>GET `/api/v1/core/rules/`<br>GET `/api/v1/core/rules/schemas/`<br>GET `/api/v1/core/rules/{code}/history/`<br>GET `/api/v1/finance/fee-types/`<br>GET `/api/v1/finance/fee-types/{code}/versions/`<br>GET `/api/v1/finance/fees/quote/`<br>GET `/api/v1/finance/mushak-settings/`<br>POST `/api/v1/finance/quote/`<br>GET `/api/v1/finance/tax/`<br>POST `/api/v1/finance/tax/preview/`<br>GET `/api/v1/fleet/card-settings/`<br>POST `/api/v1/fleet/card-settings/preview/`<br>GET `/api/v1/fleet/manufacturers/`<br>GET `/api/v1/fleet/models/`<br>GET `/api/v1/fleet/number-format/`<br>POST `/api/v1/fleet/number-format/preview/`<br>GET `/api/v1/fleet/plate-settings/`<br>POST `/api/v1/fleet/plate-settings/preview/`<br>GET `/api/v1/geo/admin-zones/`<br>GET `/api/v1/geo/admin-zones/geojson/`<br>GET `/api/v1/geo/admin-zones/{pk}/`<br>GET `/api/v1/geo/areas/`<br>GET `/api/v1/geo/areas/geojson/`<br>GET `/api/v1/geo/areas/template/`<br>GET `/api/v1/geo/areas/{pk}/`<br>GET `/api/v1/geo/op-zones/`<br>GET `/api/v1/geo/op-zones/geojson/`<br>GET `/api/v1/geo/op-zones/{pk}/`<br>GET `/api/v1/geo/restricted-roads/`<br>GET `/api/v1/geo/restricted-roads/geojson/`<br>GET `/api/v1/geo/restricted-roads/{pk}/`<br>GET `/api/v1/geo/routes/`<br>GET `/api/v1/geo/routes/geojson/`<br>GET `/api/v1/geo/routes/{pk}/`<br>GET `/api/v1/geo/slow-areas/`<br>GET `/api/v1/geo/slow-areas/geojson/`<br>GET `/api/v1/geo/slow-areas/{pk}/`<br>GET `/api/v1/geo/wards/`<br>GET `/api/v1/geo/wards/geojson/`<br>GET `/api/v1/geo/wards/{pk}/`<br>GET `/api/v1/iam/offices/`<br>GET `/api/v1/iam/offices/{pk}/`<br>GET `/api/v1/iam/signatory/`<br>GET `/api/v1/workflow/policies/`<br>GET `/api/v1/workflow/policies/roles/`<br>POST `/api/v1/workflow/policies/validate/`<br>GET `/api/v1/workflow/policies/{pk}/` |
| `page.speedometers` | GET `/api/v1/manufacturing/speedometers/`<br>GET `/api/v1/manufacturing/speedometers/{pk}/` |
| `page.users` | GET `/api/v1/iam/offices/`<br>GET `/api/v1/iam/offices/{pk}/`<br>GET `/api/v1/iam/organisations/`<br>GET `/api/v1/iam/organisations/{pk}/`<br>GET `/api/v1/iam/users/`<br>GET `/api/v1/iam/users/{pk}/`<br>GET `/api/v1/iam/users/{pk}/postings/`<br>GET `/api/v1/iam/users/{pk}/profile/`<br>GET `/api/v1/iam/users/{pk}/roles/` |
| `page.vehicles` | GET `/api/v1/compliance/annual-cycles/`<br>GET `/api/v1/compliance/annual-cycles/{pk}/`<br>GET `/api/v1/fleet/models/`<br>GET `/api/v1/fleet/registrations/`<br>GET `/api/v1/fleet/registrations/{pk}/`<br>GET `/api/v1/fleet/registrations/{pk}/fitness-renewal/`<br>POST `/api/v1/fleet/registrations/{pk}/fitness-renewal/`<br>GET `/api/v1/fleet/registrations/{pk}/history/`<br>POST `/api/v1/fleet/registrations/{pk}/requests/`<br>GET `/api/v1/fleet/vehicles/`<br>GET `/api/v1/fleet/vehicles/check-duplicates/`<br>GET `/api/v1/fleet/vehicles/{pk}/`<br>GET `/api/v1/fleet/vehicles/{pk}/batteries/`<br>GET `/api/v1/fleet/vehicles/{pk}/photos/`<br>GET `/api/v1/fleet/vehicles/{pk}/profile/`<br>GET `/api/v1/fleet/vehicles/{pk}/timeline/`<br>GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/`<br>POST `/api/v1/mobile/search/`<br>GET `/api/v1/search/` |
| `page.watch` | GET `/api/v1/tags/watch/`<br>GET `/api/v1/tags/watch/{pk}/` |
| `page.zone_dashboard` | GET `/api/v1/geo/op-zones/`<br>GET `/api/v1/geo/op-zones/geojson/`<br>GET `/api/v1/geo/wards/`<br>GET `/api/v1/reports/zone/{code}/` |
| `payment.record_counter` | GET `/api/v1/finance/counter-days/`<br>POST `/api/v1/finance/counter-days/close/`<br>POST `/api/v1/finance/invoices/{pk}/mock-pay/`<br>POST `/api/v1/finance/invoices/{pk}/pay/`<br>POST `/api/v1/finance/payments/bank-deposit/`<br>POST `/api/v1/finance/payments/counter/`<br>POST `/api/v1/finance/payments/pay-order/`<br>POST `/api/v1/finance/payments/{pk}/requery/`<br>POST `/api/v1/finance/payments/{pk}/verify/`<br>POST `/api/v1/finance/refunds/request/`<br>POST `/api/v1/workflow/drafts/{pk}/sell/` |
| `payment.reverse` | POST `/api/v1/finance/payments/{pk}/reverse/` |
| `person.create` | POST `/api/v1/person/persons/`<br>POST `/api/v1/person/persons/lookup/`<br>POST `/api/v1/person/persons/similar/`<br>POST `/api/v1/person/persons/{pk}/documents/` |
| `person.edit` | PATCH `/api/v1/person/drivers/{pk}/`<br>PATCH `/api/v1/person/persons/{pk}/`<br>POST `/api/v1/person/persons/{pk}/documents/`<br>POST `/api/v1/person/persons/{pk}/profiles/`<br>POST `/api/v1/person/persons/{pk}/training/` |
| `person.nid_verify` | POST `/api/v1/person/persons/{pk}/nid-check/`<br>POST `/api/v1/workflow/applications/{pk}/nid-check/`<br>POST `/api/v1/workflow/wizard/nid-check/` |
| `person.verify_nid` | POST `/api/v1/person/persons/{pk}/documents/{doc_id}/verify/`<br>POST `/api/v1/person/persons/{pk}/relink-account/`<br>POST `/api/v1/person/persons/{pk}/verify-nid/`<br>POST `/api/v1/workflow/applications/{pk}/verify-nid/` |
| `profile.view_via_qr` | GET `/api/v1/mobile/dashboard/`<br>POST `/api/v1/mobile/scan/` |
| `reconciliation.manage` | POST `/api/v1/finance/counter-days/{pk}/verify/`<br>POST `/api/v1/finance/payments/{pk}/requery/`<br>POST `/api/v1/finance/payments/{pk}/verify/`<br>GET `/api/v1/finance/reconciliations/`<br>POST `/api/v1/finance/reconciliations/`<br>POST `/api/v1/finance/reconciliations/lines/{pk}/resolve/`<br>GET `/api/v1/finance/reconciliations/{pk}/`<br>POST `/api/v1/finance/refunds/{pk}/payout/` |
| `registration.handover` | GET `/api/v1/fleet/registrations/{pk}/handover/`<br>POST `/api/v1/fleet/registrations/{pk}/handover/cancel/`<br>POST `/api/v1/fleet/registrations/{pk}/handover/resend/`<br>POST `/api/v1/fleet/registrations/{pk}/handover/start/`<br>POST `/api/v1/fleet/registrations/{pk}/handover/verify/` |
| `registration.issue_documents` | GET `/api/v1/fleet/registrations/{pk}/blue-book-pdf/`<br>POST `/api/v1/fleet/registrations/{pk}/regenerate/`<br>POST `/api/v1/fleet/registrations/{pk}/reissue-qr/`<br>POST `/api/v1/workflow/applications/{pk}/retry-issuance/` |
| `registration.print_card` | POST `/api/v1/fleet/registrations/{pk}/card-fee-invoice/`<br>POST `/api/v1/fleet/registrations/{pk}/card-owner-photo/`<br>GET `/api/v1/fleet/registrations/{pk}/card-pdf/`<br>GET `/api/v1/fleet/registrations/{pk}/card-status/`<br>POST `/api/v1/fleet/registrations/{pk}/print-card/` |
| `registration.print_plate` | GET `/api/v1/fleet/registrations/{pk}/plate-pdf/`<br>POST `/api/v1/fleet/registrations/{pk}/print-fee-invoice/`<br>POST `/api/v1/fleet/registrations/{pk}/print-plate/`<br>GET `/api/v1/fleet/registrations/{pk}/print-status/` |
| `registration.reject` | POST `/api/v1/workflow/applications/{pk}/regenerate-rejection-letter/` |
| `registration.suspend` | POST `/api/v1/fleet/registrations/{pk}/reinstate/`<br>POST `/api/v1/fleet/registrations/{pk}/suspend/` |
| `registration.suspend_for_case` | POST `/api/v1/fleet/registrations/{pk}/suspend/` |
| `report.export` | POST `/api/v1/reports/exports/`<br>GET `/api/v1/reports/exports/{pk}/`<br>GET `/api/v1/reports/exports/{pk}/download/`<br>POST `/api/v1/reports/fixed/reports/{key}/export/` |
| `report.operations` | GET `/api/v1/reports/fixed/chassis-registrations/`<br>GET `/api/v1/reports/fixed/manufacturer-production/`<br>GET `/api/v1/reports/forms-outside-system/` |
| `ride.manage_drivers` | GET `/api/v1/ride/admin/drivers/`<br>GET `/api/v1/ride/admin/drivers/{pk}/`<br>POST `/api/v1/ride/admin/drivers/{pk}/approve/`<br>POST `/api/v1/ride/admin/drivers/{pk}/refuse/`<br>POST `/api/v1/ride/admin/drivers/{pk}/reinstate/`<br>POST `/api/v1/ride/admin/drivers/{pk}/suspend/`<br>POST `/api/v1/ride/admin/drivers/{pk}/unlink/`<br>GET `/api/v1/ride/admin/vehicles/{pk}/drivers/`<br>POST `/api/v1/ride/admin/vehicles/{pk}/drivers/` |
| `ride.manage_riders` | POST `/api/v1/ride/admin/riders/search/`<br>POST `/api/v1/ride/admin/riders/{pk}/block/`<br>POST `/api/v1/ride/admin/riders/{pk}/end-sessions/`<br>POST `/api/v1/ride/admin/riders/{pk}/unblock/` |
| `ride.monitor` | POST `/api/v1/ride/admin/trips/{pk}/cancel/` |
| `ride.tariff.approve` | GET `/api/v1/ride/admin/places/`<br>GET `/api/v1/ride/admin/tariffs/`<br>POST `/api/v1/ride/admin/tariffs/calculate/`<br>GET `/api/v1/ride/admin/tariffs/{pk}/`<br>POST `/api/v1/ride/admin/tariffs/{pk}/approve/`<br>POST `/api/v1/ride/admin/tariffs/{pk}/retire/` |
| `ride.tariff.edit` | GET `/api/v1/ride/admin/places/`<br>GET `/api/v1/ride/admin/tariffs/`<br>POST `/api/v1/ride/admin/tariffs/`<br>POST `/api/v1/ride/admin/tariffs/calculate/`<br>GET `/api/v1/ride/admin/tariffs/{pk}/`<br>PATCH `/api/v1/ride/admin/tariffs/{pk}/`<br>POST `/api/v1/ride/admin/tariffs/{pk}/retire/` |
| `ride.view` | GET `/api/v1/ride/admin/areas/`<br>GET `/api/v1/ride/admin/drivers/`<br>GET `/api/v1/ride/admin/drivers/{pk}/`<br>GET `/api/v1/ride/admin/places/`<br>GET `/api/v1/ride/admin/places/{pk}/`<br>POST `/api/v1/ride/admin/riders/search/`<br>GET `/api/v1/ride/admin/tariffs/`<br>POST `/api/v1/ride/admin/tariffs/calculate/`<br>GET `/api/v1/ride/admin/tariffs/{pk}/`<br>GET `/api/v1/ride/admin/vehicles/{pk}/drivers/` |
| `role.manage` | POST `/api/v1/iam/roles/`<br>PUT `/api/v1/iam/roles/{pk}/`<br>PATCH `/api/v1/iam/roles/{pk}/`<br>DELETE `/api/v1/iam/roles/{pk}/`<br>PUT `/api/v1/iam/roles/{pk}/permissions/` |
| `settings.card_manage` | GET `/api/v1/fleet/card-settings/`<br>PUT `/api/v1/fleet/card-settings/`<br>POST `/api/v1/fleet/card-settings/preview/` |
| `settings.dscc.chassis` | GET `/api/v1/fleet/chassis-policy/`<br>POST `/api/v1/fleet/chassis-policy/turn-all-off/` |
| `settings.dscc.ride` | GET `/api/v1/ride/admin/areas/`<br>POST `/api/v1/ride/admin/areas/`<br>PATCH `/api/v1/ride/admin/areas/{pk}/`<br>GET `/api/v1/ride/admin/places/`<br>POST `/api/v1/ride/admin/places/`<br>GET `/api/v1/ride/admin/places/{pk}/`<br>PATCH `/api/v1/ride/admin/places/{pk}/` |
| `settings.fees_manage` | PATCH `/api/v1/finance/fee-types/versions/{pk}/`<br>DELETE `/api/v1/finance/fee-types/versions/{pk}/`<br>POST `/api/v1/finance/fee-types/{code}/versions/` |
| `settings.fleet_masters_manage` | POST `/api/v1/fleet/manufacturers/`<br>PATCH `/api/v1/fleet/manufacturers/{pk}/`<br>POST `/api/v1/fleet/models/`<br>POST `/api/v1/fleet/models/{pk}/withdraw/` |
| `settings.geo_manage` | POST `/api/v1/geo/admin-zones/`<br>PUT `/api/v1/geo/admin-zones/{pk}/`<br>PATCH `/api/v1/geo/admin-zones/{pk}/`<br>PUT `/api/v1/geo/op-zones/{pk}/`<br>PATCH `/api/v1/geo/op-zones/{pk}/`<br>POST `/api/v1/geo/restricted-roads/`<br>PUT `/api/v1/geo/restricted-roads/{pk}/`<br>PATCH `/api/v1/geo/restricted-roads/{pk}/`<br>POST `/api/v1/geo/routes/`<br>PUT `/api/v1/geo/routes/{pk}/`<br>PATCH `/api/v1/geo/routes/{pk}/`<br>POST `/api/v1/geo/slow-areas/`<br>PUT `/api/v1/geo/slow-areas/{pk}/`<br>PATCH `/api/v1/geo/slow-areas/{pk}/`<br>POST `/api/v1/geo/wards/assign/`<br>PUT `/api/v1/geo/wards/{pk}/`<br>PATCH `/api/v1/geo/wards/{pk}/`<br>POST `/api/v1/iam/offices/`<br>PUT `/api/v1/iam/offices/{pk}/`<br>PATCH `/api/v1/iam/offices/{pk}/` |
| `settings.number_format_manage` | GET `/api/v1/fleet/number-format/`<br>PUT `/api/v1/fleet/number-format/`<br>POST `/api/v1/fleet/number-format/preview/` |
| `settings.plate_manage` | GET `/api/v1/fleet/plate-settings/`<br>PUT `/api/v1/fleet/plate-settings/`<br>POST `/api/v1/fleet/plate-settings/preview/` |
| `settings.police.enforcement` | GET `/api/v1/enforcement/offence-types/`<br>POST `/api/v1/enforcement/offence-types/`<br>GET `/api/v1/enforcement/offence-types/{pk}/`<br>PATCH `/api/v1/enforcement/offence-types/{pk}/`<br>POST `/api/v1/enforcement/offence-types/{pk}/change-fine/`<br>POST `/api/v1/enforcement/offence-types/{pk}/delete-fine/`<br>GET `/api/v1/enforcement/offence-types/{pk}/versions/` |
| `settings.police.fitness` | POST `/api/v1/compliance/checklists/` |
| `settings.policies_manage` | POST `/api/v1/workflow/policies/`<br>PUT `/api/v1/workflow/policies/{pk}/`<br>POST `/api/v1/workflow/policies/{pk}/activate/`<br>POST `/api/v1/workflow/policies/{pk}/deactivate/` |
| `settings.rules_manage` | POST `/api/v1/core/calendar/import/`<br>PUT `/api/v1/core/calendar/{day}/`<br>DELETE `/api/v1/core/calendar/{day}/`<br>PATCH `/api/v1/core/rules/versions/{pk}/`<br>DELETE `/api/v1/core/rules/versions/{pk}/`<br>POST `/api/v1/core/rules/{code}/versions/` |
| `settings.signatory_manage` | GET `/api/v1/iam/signatory/`<br>PUT `/api/v1/iam/signatory/` |
| `slot.manage` | GET `/api/v1/police/places/`<br>GET `/api/v1/police/slots/`<br>POST `/api/v1/police/slots/publish/`<br>POST `/api/v1/police/slots/{pk}/close/` |
| `speedometer.manage` | POST `/api/v1/manufacturing/speedometers/`<br>PATCH `/api/v1/manufacturing/speedometers/{pk}/` |
| `staff.manage_profiles` | GET `/api/v1/iam/users/{pk}/postings/`<br>POST `/api/v1/iam/users/{pk}/postings/`<br>GET `/api/v1/iam/users/{pk}/profile/`<br>PATCH `/api/v1/iam/users/{pk}/profile/`<br>PUT `/api/v1/iam/users/{pk}/profile/photo/`<br>PUT `/api/v1/iam/users/{pk}/profile/signature/`<br>DELETE `/api/v1/iam/users/{pk}/profile/signature/` |
| `tags.allocate` | GET `/api/v1/fleet/manufacturers/`<br>GET `/api/v1/fleet/models/`<br>GET `/api/v1/tags/allocations/`<br>POST `/api/v1/tags/allocations/`<br>GET `/api/v1/tags/allocations/{pk}/`<br>POST `/api/v1/tags/allocations/{pk}/hand-over/`<br>GET `/api/v1/tags/allocations/{pk}/pdf/`<br>GET `/api/v1/tags/replacements/`<br>GET `/api/v1/tags/replacements/{pk}/`<br>POST `/api/v1/tags/replacements/{pk}/decide/` |
| `tags.block` | POST `/api/v1/tags/tags/{pk}/block/`<br>POST `/api/v1/tags/tags/{pk}/unblock/` |
| `tags.install` | GET `/api/v1/tags/portal/allocations/`<br>POST `/api/v1/tags/portal/allocations/install/`<br>GET `/api/v1/tags/portal/allocations/replacements/`<br>POST `/api/v1/tags/portal/allocations/replacements/request/`<br>GET `/api/v1/tags/portal/allocations/{pk}/`<br>GET `/api/v1/tags/portal/allocations/{pk}/pdf/`<br>POST `/api/v1/tags/portal/allocations/{pk}/receive/` |
| `tags.manage_batches` | POST `/api/v1/tags/batches/`<br>POST `/api/v1/tags/batches/{pk}/close/`<br>POST `/api/v1/tags/batches/{pk}/export/`<br>POST `/api/v1/tags/batches/{pk}/import-manifest/`<br>POST `/api/v1/tags/simulator/` |
| `tags.manage_readers` | GET `/api/v1/tags/readers/`<br>POST `/api/v1/tags/readers/`<br>GET `/api/v1/tags/readers/{pk}/`<br>POST `/api/v1/tags/readers/{pk}/disable/`<br>POST `/api/v1/tags/readers/{pk}/enable/`<br>POST `/api/v1/tags/readers/{pk}/rotate/` |
| `tags.plate_desk` | GET `/api/v1/tags/plate-orders/`<br>POST `/api/v1/tags/plate-orders/`<br>GET `/api/v1/tags/plate-orders/{pk}/`<br>POST `/api/v1/tags/plate-orders/{pk}/bind/`<br>POST `/api/v1/tags/plate-orders/{pk}/fit/`<br>GET `/api/v1/tags/plate-orders/{pk}/pdf/`<br>GET `/api/v1/tags/plates/old/` |
| `tags.verify` | GET `/api/v1/mobile/vehicles/{pk}/tags/`<br>POST `/api/v1/mobile/vehicles/{pk}/tags/`<br>POST `/api/v1/mobile/vehicles/{pk}/tags/simulate/`<br>POST `/api/v1/tags/plates/check/`<br>POST `/api/v1/tags/vehicles/{pk}/chip-check/`<br>POST `/api/v1/tags/verify/nfc/`<br>POST `/api/v1/tags/verify/uhf/` |
| `tags.view` | GET `/api/v1/tags/batches/`<br>GET `/api/v1/tags/batches/{pk}/`<br>GET `/api/v1/tags/events/`<br>GET `/api/v1/tags/options/`<br>GET `/api/v1/tags/tags/`<br>GET `/api/v1/tags/tags/{pk}/` |
| `user.manage` | POST `/api/v1/iam/users/`<br>PUT `/api/v1/iam/users/{pk}/`<br>PATCH `/api/v1/iam/users/{pk}/`<br>POST `/api/v1/iam/users/{pk}/disable/`<br>POST `/api/v1/iam/users/{pk}/enable/`<br>POST `/api/v1/iam/users/{pk}/roles/`<br>PATCH `/api/v1/iam/users/{pk}/roles/{assignment_id}/`<br>DELETE `/api/v1/iam/users/{pk}/roles/{assignment_id}/` |
| `user.reset_password` | POST `/api/v1/iam/users/{pk}/resend-setup/`<br>POST `/api/v1/iam/users/{pk}/reset-password/` |
| `vehicle.manage` | POST `/api/v1/fleet/vehicles/`<br>GET `/api/v1/fleet/vehicles/check-duplicates/`<br>PATCH `/api/v1/fleet/vehicles/{pk}/`<br>POST `/api/v1/fleet/vehicles/{pk}/assign-driver/`<br>POST `/api/v1/fleet/vehicles/{pk}/assign-garage/`<br>POST `/api/v1/fleet/vehicles/{pk}/end-assignment/`<br>POST `/api/v1/fleet/vehicles/{pk}/photos/`<br>POST `/api/v1/fleet/vehicles/{pk}/replace-battery/` |
| `violation.record` | POST `/api/v1/enforcement/cases/`<br>POST `/api/v1/enforcement/cases/file/`<br>GET `/api/v1/enforcement/cases/options/`<br>POST `/api/v1/enforcement/cases/preview/`<br>POST `/api/v1/enforcement/cases/search/`<br>POST `/api/v1/enforcement/cases/{pk}/attach-evidence/`<br>GET `/api/v1/licensing/licences/{pk}/`<br>GET `/api/v1/mobile/cases/`<br>POST `/api/v1/mobile/cases/`<br>POST `/api/v1/mobile/cases/preview/`<br>GET `/api/v1/mobile/cases/{pk}/`<br>GET `/api/v1/mobile/dashboard/`<br>GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/files/{pk}/`<br>GET `/api/v1/mobile/offences/`<br>GET `/api/v1/mobile/profile/{kind}/{pk}/`<br>POST `/api/v1/mobile/search/` |
| `watch.manage` | POST `/api/v1/tags/watch/{pk}/acknowledge/`<br>POST `/api/v1/tags/watch/{pk}/dismiss/`<br>POST `/api/v1/tags/watch/{pk}/open-case/` |

<!-- END GENERATED: rbac_endpoints -->
