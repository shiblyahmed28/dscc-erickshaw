# Development prompts

Start with [`CLAUDE_CODE_PLAYBOOK.md`](CLAUDE_CODE_PLAYBOOK.md) (exact messages for Claude Code, every sub-phase) and [`HOW_TO_USE.md`](HOW_TO_USE.md) (phase runbooks, free-model chunks, exit checks).

| Prompt | Status |
| --- | --- |
| [P0.1 Repository & Docker stack](P0.1-repo-docker.md) | ready |
| [P0.2 Backend skeleton](P0.2-backend-skeleton.md) | ready |
| [P0.3 Frontend shell](P0.3-frontend-shell.md) | ready |
| [P0.4 Keycloak & authentication](P0.4-keycloak-auth.md) | ready |
| [P0.5 CI & quality gates](P0.5-ci-quality-gates.md) | ready |
| [P1.1 Core framework](P1.1-core-framework.md) | ready |
| [P1.2 Identity & access](P1.2-identity-access.md) | ready |
| [P1.3 Geo masters](P1.3-geo-masters.md) | ready |
| [P1.4 Rules, fees & calendar admin](P1.4-rules-fees-calendar.md) | ready |
| [P2.1 Person registry](P2.1-person-registry.md) | ready |
| [P2.2 Vehicles, ownership, garages & assignments](P2.2-vehicles-garages.md) | ready |
| [P2.3 Assisted entry wizard](P2.3-assisted-entry-wizard.md) | ready |
| [P2.4 Profiles & timeline](P2.4-profiles-360.md) | ready |
| [P3.1 Citizen apply & track](P3.1-citizen-apply-track.md) | ready |
| [P3.2 Approval engine](P3.2-approval-engine.md) | ready |
| [P3.3 Fitness & inspection](P3.3-fitness-inspection.md) | ready |
| [P3.4 Registration issuance](P3.4-registration-issuance.md) | ready |
| [P3.5 Limits, rejection, appeals, other types](P3.5-limits-rejection-appeals.md) | ready |
| [P3.6 Notifications](P3.6-notifications.md) | ready |
| [P4.1 Invoices, dues & annual cycles](P4.1-invoices-annual-cycles.md) | ready |
| [P4.2 Payment channels](P4.2-payment-channels.md) | ready |
| [P4.3 Finance operations](P4.3-finance-operations.md) | ready |
| [P5.1 Status view & KPI layer](P5.1-status-kpi-layer.md) | ready |
| [P5.2 Admin & zone dashboards](P5.2-admin-dashboard.md) | ready |
| [P5.3 Map view](P5.3-map-view.md) | ready |
| [P5.4 Reports](P5.4-reports.md) | ready |
| [P5.5 Demo data & demo script](P5.5-demo-data.md) | ready |
| [P6.1 QR scan & verify](P6.1-scan-verify.md) | ready |
| [P6.2 Enforcement](P6.2-enforcement.md) | ready |
| [P6.3 Complaints & accidents](P6.3-complaints-accidents.md) | ready |
| [P7.1 Security hardening](P7.1-security-hardening.md) | ready |
| [P7.2 Performance & scalability](P7.2-performance.md) | ready |
| [P7.3 Deployment & operations](P7.3-deployment-operations.md) | ready |
| [P7.4 UAT, data migration, training & go-live](P7.4-uat-migration-training.md) | ready |
| [P8.1 Assistant tools & query understanding](P8.1-assistant-tools.md) | ready |
| [P8.2 Local LLM runtime & Ask panel](P8.2-local-llm-ask-panel.md) | ready |
| [P8.3 Evaluation & model choice](P8.3-evaluation-model-choice.md) | ready |
| [P9.1 GPS devices & ingestion (optional)](P9.1-gps-devices-ingestion.md) | ready |
| [P9.2 Geofencing, live map & replay (optional)](P9.2-geofencing-live-map.md) | ready |
| [P9.3 NID ownership & DNCC sharing](P9.3-nid-ownership-dncc-sharing.md) | ready |

**All 40 prompts are written.**

One prompt per sub-phase, added after the work plan is approved: `P<n.m>-<slug>.md` (e.g. `P0.1-repo-docker.md`).

Every prompt has the same sections:

1. **Goal** — one paragraph
2. **Read first** — exact docs and sections
3. **Scope** — in / out
4. **Steps** — ordered build steps (models → services → API → UI → tests)
5. **Files** — to create / change
6. **Done when** — acceptance checks (copied from WORKPLAN.md, expanded)
7. **Tests to write** — named cases
8. **Verify** — commands to run and expected results
9. **Update docs** — TODO.md, CHANGELOG.md, others
10. **Report** — format from CLAUDE.md

Use with Claude Code: open the repo, then paste or reference the prompt (`Follow docs/prompts/P0.1-repo-docker.md`). With other agents, give them `AGENTS.md` plus the prompt file.


## Revision R (Nov 2026 change request)

Read [`../REVISION_R.md`](../REVISION_R.md) first. Order: P5.3 → R0.1 → R1.1 → R1.2 → R1.3 → R2.1 → R2.2 → R2.3 → R3.1 → R3.2 → R3.3 → R4.1 → R4.2 → P4.2 → R7.1 → P4.3 → R5.1 → R5.2 → R5.3 → R6.1 → P5.4 → P6.1 → P5.5 → P6.2 → …

| ID | Prompt |
| --- | --- |
| R0.1 | [Adopt the revision plan, align the docs, remove demo data](R0.1-adopt-revision-reset-data.md) |
| R1.1 | [Colour zones, administrative zones, 75 wards and boundaries](R1.1-zones-wards-boundaries.md) |
| R1.2 | [Areas (মহল্লা/এলাকা) inside wards: master, per-ward text entry, import from the map](R1.2-areas-master.md) |
| R1.3 | [Structured addresses with area dropdown, ward auto-fill, and map update](R1.3-addresses-and-map.md) |
| R2.1 | [Staff profiles, signatory setting, inspector/countersigner names](R2.1-staff-profile-signatory.md) |
| R2.2 | [Police role, 30-day sessions, login-only QR links](R2.2-police-role-login-qr.md) |
| R2.3 | [Document and photo viewer; photos on owner and vehicle profiles](R2.3-documents-photos-viewer.md) |
| R3.1 | [Manufacturer and chassis master with Excel import](R3.1-manufacturer-chassis-master.md) |
| R3.2 | [Select chassis in applications; manual entry flag for approvers](R3.2-chassis-selection-in-applications.md) |
| R3.3 | [Mock NID portal and "Verify NID" check](R3.3-mock-nid-portal.md) |
| R4.1 | [VAT and Tax engine on every fee](R4.1-vat-tax-engine.md) |
| R4.2 | [Mushak-6.3 tax invoice PDF and VAT reports](R4.2-mushak-6-3-vat-reports.md) |
| R5.1 | [Configurable registration/plate number and Bangla calendar dates](R5.1-number-format-bangla-calendar.md) |
| R5.2 | [DSCC licence plate PDF (yellow layout, login-only QR)](R5.2-licence-plate-pdf.md) |
| R5.3 | [Registration card PDF (two-sided, A6 and card printer)](R5.3-registration-card-pdf.md) |
| R6.1 | [Owner information change application](R6.1-owner-information-change.md) |
| R7.1 | [Seat capacity 2/4 and the "Registration fee due" stage before final approval](R7.1-seat-capacity-registration-fee-stage.md) |

Amended originals (see their section 0): P3.2, P4.1, P4.2, P4.3, P5.4, P5.5, P6.1, P6.2, P7.1, P8.1.


## Revision W (25 Nov 2026 workflow redesign) — current

Read [`../REVISION_W.md`](../REVISION_W.md) first. Run in this order; ★ = strongest model + review.

| ID | Prompt | ★ |
| --- | --- | --- |
| W0.1 | [Clean baseline, data reset, area list](W0.1-clean-baseline-reset.md) |  |
| W0.2 | [Re-baseline the docs to Revision W](W0.2-rebaseline-docs.md) |  |
| W1.1 | [Organisations, organisation-scoped roles and admins](W1.1-organisations-scoped-roles.md) | ★ |
| W1.2 | [Master settings split: DSCC, Police, System](W1.2-settings-split.md) |  |
| W1.3 | [Police branding, header user box, two portal ports](W1.3-branding-header-two-ports.md) |  |
| W2.1 | [Citizen accounts: email or mobile, OTP, password, one per NID](W2.1-citizen-accounts.md) | ★ |
| W2.2 | [Notification matrix, SMS adapter, push placeholder](W2.2-notification-matrix-sms.md) |  |
| W3.1 | [Payees and payment channels](W3.1-payees-channels.md) | ★ |
| W3.2 | [Refunds, reconciliation, day-close, revenue from payments](W3.2-finance-operations.md) | ★ |
| W4.1 | [Manufacturer portal: licence, capacities, models, chassis batches](W4.1-manufacturer-portal.md) |  |
| W4.2 | [Chassis approval: DSCC verification, CRO approval](W4.2-chassis-approval.md) |  |
| W5.1 | [Workflow engine for the new flow: statuses, stages, tracker, checks, routing](W5.1-workflow-engine-new-flow.md) | ★ |
| W5.2 | [Buy Form: online, counter, pay order, legacy](W5.2-buy-form.md) |  |
| W5.3 | [Form-1 (Schedule I) application and Bangla PDF](W5.3-form1-application.md) |  |
| W6.1 | [Police divisions, routing, inspection slots and booking](W6.1-police-routing-booking.md) |  |
| W6.2 | [Inspection, countersign and Form-4 PDF](W6.2-inspection-countersign-form4.md) | ★ |
| W6.3 | [Fitness renewal, police dashboard and map](W6.3-fitness-renewal-police-views.md) |  |
| W7.1 | [Registration fee, DSCC verification and CRO decision](W7.1-registration-fee-dscc-decision.md) | ★ |
| W7.2 | [Issuance, Form-3 plate template and OTP handover](W7.2-issuance-collection-otp.md) |  |
| W8.1 | [Services: owner data, vehicle data, transfer, driver change](W8.1-services-after-registration.md) |  |
| W8.2 | [Yearly renewal fee, dues on profiles, suspend/cancel](W8.2-renewals-registration-actions.md) |  |
| W9.1 | [Garage management (admin)](W9.1-garage-management.md) |  |
| W9.2 | [Driver licence management](W9.2-driver-licence-management.md) |  |
| W10.1 | [Enforcement: Rule 19 cases, evidence, fines](W10.1-enforcement-cases.md) | ★ |
| W10.2 | [Accidents to DSCC, violation history on profiles](W10.2-accidents-violation-history.md) |  |
| W11.1 | [Reports and dynamic report builder](W11.1-reports-builder.md) |  |
| W12.1 | [New demo data and demo script](W12.1-demo-data.md) |  |
| W12.2 | [Full end-to-end check and audit](W12.2-full-e2e-audit.md) |  |

Superseded (do not build): R6.1, R7.1, P4.3, P5.4, P5.5, P6.1–P6.3, P8.x, P9.x.
