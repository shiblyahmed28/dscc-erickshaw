# DOC1: screenshots for the technical proposal and the user manual

`make docs-shots` produces `dist/docs-screens.zip`: `en/` and `bn/` screens, `pdf/` (page 1 of the
generated documents), `mobile/` (when captured), `manifest.json` and `manifest.md`. The images are
not committed.

It runs on a **throwaway Compose project** (`dscc-shots`, its own ports, secrets and volumes, mock
payment and SMS, the mail catcher). The dev stack and its database are not touched, and the project
is **not** part of `make e2e`.

```bash
make docs-shots                                   # start, seed, set up, capture, zip
bash frontend/e2e/docs/stack.sh capture           # capture again; SHOTS="S-05 S-14" LANGS=en narrow it
bash frontend/e2e/docs/stack.sh zip               # manifest and zip from what is in out/
bash frontend/e2e/docs/stack.sh down              # stop the stack; its volumes are kept
SHOTS_PROJECT=dscc-shots2 make docs-shots         # a second, empty stack (stop the first one first)
bash scripts/docs/mobile_shots.sh                 # the A shots again, from a running Android emulator
```

`make docs-shots` also takes the mobile shots when an emulator is running; without one they are
listed as skipped. The script installs the `local` build of the app (pointed at this stack) on the
emulator and clears that app's data.

| File                            | What it is                                                                  |
| ------------------------------- | --------------------------------------------------------------------------- |
| `shots.ts`                      | The shot list as data: id, titles, one-sentence captions, role, where used  |
| `screens.spec.ts`               | Opens each screen per language and takes the picture; downloads the PDFs    |
| `prepare.py`                    | The records the shots need on top of `seed_demo`, made through the services |
| `stack.sh`, `compose.shots.yml` | The throwaway stack                                                         |
| `build_manifest.py`             | `manifest.json`, `manifest.md` and the zip                                  |

**Passwords and codes.** The passwords are generated into `backups/docs-shots.env` (git-ignored) on
the first run. They are typed only into masked fields, no screen with a one-time code or an
authenticator secret is opened (the demo officers carry the realm's `mfa-exempt-e2e` role), and the
SMS log shows a code as hidden.

## What each shot shows, and where its data comes from

`seed_demo` (X10.4) gives 40 registered e-rickshaws, applications in progress, licences, committee
rounds, cases and payments. `prepare.py` adds the rest.

| Shot             | Screen                                              | Data and helper                                                                                                                                             |
| ---------------- | --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S-01, S-02, S-03 | Public homepage (desktop, phone), sign-in choice    | None needed                                                                                                                                                 |
| S-03b, S-04      | Keycloak sign-in, citizen sign-up                   | None needed; nothing is typed                                                                                                                               |
| S-05, S-11       | Citizen home, paying a due                          | A citizen with one registered e-rickshaw and an unpaid fitness fee (`vehicles.application`)                                                                 |
| S-06             | Owner details                                       | A seeded owner whose NID link is verified (`approvals.verify_citizen_link`). The citizen wizard has no owner step, so this is the profile page              |
| S-07             | Refusal at the per-NID limit                        | An owner holding 5 e-rickshaws and an online draft for a sixth. `stack.sh` sets the rule to BLOCK for this shot only (the default, WARN, accepts and flags) |
| S-08             | Documents step                                      | An online draft filled up to the documents (`citizen.services`)                                                                                             |
| S-09             | Application tracking                                | A seeded application under DSCC verification                                                                                                                |
| S-10             | Booking the inspection                              | A paid fitness fee, and slots published at every inspection place                                                                                           |
| S-12             | Notifications                                       | Messages are stored in the reader's language: the English run uses a citizen who chose English                                                              |
| S-13             | Assistant                                           | Two questions asked                                                                                                                                         |
| S-14, S-15       | Officer dashboard, map                              | Seeded data; the KPI tables are refreshed                                                                                                                   |
| S-16             | NID lookup at the counter                           | A new counter draft (`/workflow/drafts/`) and a seeded owner's NID                                                                                          |
| S-17, S-17b      | Recording a payment, receipt                        | An unpaid due of the city, and a paid application                                                                                                           |
| S-18, S-21       | DSCC verification, approvals queue                  | The officer has claimed one verification task                                                                                                               |
| S-19, S-20       | Inspection checklist, countersign                   | A started inspection; a passed one waiting for the countersign                                                                                              |
| S-22             | Vehicle profile with QR                             | A seeded registered e-rickshaw                                                                                                                              |
| S-23, S-24       | A case, case list                                   | The case is filed through the API during the run                                                                                                            |
| S-25, S-26       | Manufacturer models and chassis                     | The seeded maker, with two chassis in draft                                                                                                                 |
| S-27             | Committee vote                                      | A seeded manufacturer licence round                                                                                                                         |
| S-28, S-29       | Exam scores, site visit                             | Signed checklists of the seeded licences                                                                                                                    |
| S-30, S-31       | Reports, zone revenue chart                         | Seeded payments. The revenue reports themselves have no chart, so the chart is the zone dashboard's                                                         |
| S-32, S-33       | Role editor, limited menu                           | A custom role `zone_help_desk`, two zones, one officer                                                                                                      |
| S-34, S-35, S-36 | Audit log, SMS log, settings                        | What the setup itself wrote                                                                                                                                 |
| S-37 … S-40      | Not built (X12, X13, X15)                           | Listed as skipped                                                                                                                                           |
| D-01 … D-06      | Card, Blue Book, plate, receipt, licence, checklist | A sample signature (generated), card and plate printed once with the mock fee                                                                               |
| A-01 … A-04      | Officer mobile app                                  | `scripts/docs/mobile_shots.sh`                                                                                                                              |
| A-05 … A-08      | Citizen mobile app                                  | Not built (the citizen app has sign-in only)                                                                                                                |

## Notes for the writer

- The test payment gateway is on screen in the payment shot.
- Demo records are created within minutes of each other, so the trend charts show one day.
- Text typed by people (names, addresses, notices) stays in the language it was entered in.
