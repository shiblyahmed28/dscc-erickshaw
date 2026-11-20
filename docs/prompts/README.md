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
