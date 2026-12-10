# X13 — Smart plates (QR + NFC + UHF RFID) and secure chassis chips

> Revision X · Phase X13 (5 sub-phases) · Depends on: X12 done (or current master if X12 is postponed) · The hardware can arrive later: every sub-phase works first with a **software tag simulator**, so the system is built and tested before a single chip is bought.

| ID | Title | Model | Review |
| --- | --- | --- | --- |
| X13.1 | Tag security core: key management, tag registry, verification engine, simulator | **Opus 5.5** | ★ independent session |
| X13.2 | Chassis chips: issued to manufacturers with DSCC chassis numbers, installed, sold, verified at fitness inspection | **Opus 5.5** | ★ |
| X13.3 | Smart plates: production order, binding at issuance and handover, three-way check (QR + NFC + RFID), swap alarms | Sonnet 5.5 | self |
| X13.4 | UHF reader gateway and checkpoints (handheld and fixed readers) | Sonnet 5.5 | self |
| X13.5 | Reports, alerts, manuals, end to end with simulated and (if delivered) real tags; `/audit-phase X13` | Sonnet 5.5 | the audit |

The officer mobile app gets the phone side (NFC tap) in **M7.1** (`mobileapp/docs/prompts/M7.1-nfc-plate-and-chassis-chip.md`).

---

## 0. Shared part

### 0.1 What DSCC asked for

1. **Plates that cannot be moved.** A plate carries a QR code **and** RFID. Someone who puts another vehicle's plate on their e-rickshaw is detected.
2. **A "smart" licence plate.**
3. **A unique, cryptographic chip per chassis.** DSCC gives the manufacturer one chip per approved e-rickshaw, optionally with DSCC-assigned chassis numbers. The manufacturer fixes it to the chassis number plate. At the fitness inspection, the inspector checks that the chip is the one issued with that chassis number.

### 0.2 The design (decided; ADRs in X13.1)

| Item | Technology | Why |
| --- | --- | --- |
| **Chassis chip** | **NFC tag NXP NTAG 424 DNA TagTamper** in a rugged on-metal housing, riveted to the chassis number plate with its **tamper loop** running through a rivet or seal | Any NFC Android phone reads it. AES-128 and **SUN** give a fresh message signed by the chip (a CMAC) on every tap, so a copied message does not pass twice. The tamper loop shows if the chip was opened or moved. |
| **Plate, phone check** | the same **NTAG 424 DNA TagTamper**, laminated inside the plate, its loop across the rivet holes | Officers' phones can tap it; removing the plate from the vehicle breaks the loop |
| **Plate, drive-by check** | **UHF RAIN RFID NXP UCODE DNA** inlay inside the plate (destructible: antenna breaks if peeled) | Read from several metres by handheld or fixed UHF readers. It supports AES tag authentication (ISO/IEC 29167-10), so the tag's answer cannot be simply copied. Phones cannot read UHF, so this is for readers only. |
| **Plate, visual check** | the existing **QR** (token URL) | Works with any camera; also the fallback |
| **Optional third factor** | a UHF windscreen or body sticker (destructible) | A plate moved to another vehicle no longer matches the vehicle's sticker |

**"Smart plate"** therefore means a retro-reflective metal plate with QR, NFC and UHF, bound in the system to the registration, the vehicle's chassis chip and (optionally) the body sticker. Electronic-ink plates are out of scope: too costly and fragile for e-rickshaws.

**How a swap is caught:** every check compares what was read with what the system bound together at issuance:
- plate QR → registration R;
- plate NFC → plate P → registration R;
- chassis chip → chassis C → registration R.

Any disagreement is a **mismatch**: the inspection fails, the registration is flagged, and DSCC and Police are alerted. A failed cryptographic check or a counter that goes backwards means a **cloned or fake tag**: the same alarm, plus the tag is blocked.

### 0.3 How the cryptography works (for the implementer)

- **NTAG 424 DNA SUN:** the tag is personalised so that each tap produces an NDEF URL such as `https://<host>/t/<kind>?picc=<encrypted UID+counter>&cmac=<8 bytes>` (and a tamper status for TagTamper). The server:
  1. decrypts PICC data with the **SDM meta-read key**;
  2. derives the session MAC key from the **per-tag file key**;
  3. checks the CMAC;
  4. checks that the counter is **greater than the last counter seen** for that UID (replay and clone protection);
  5. reads the tamper flag.

  Follow NXP AN12196 for the exact formats and the test vectors.
- **Per-tag keys:** never one shared key. Each tag's keys are **diversified** from a DSCC master key and the tag UID (NXP AN10922, AES-128 CMAC-based diversification). Only the master keys must be protected.
- **Master keys:**
  - kept out of the database and the repository;
  - provided to the backend by environment or secret file, encrypted at rest, with a key id for rotation;
  - production: an HSM, or at least a separate secrets file readable only by the backend container.

  Development and tests use fixed **test keys** (the AN12196 vectors), never production keys.
- **UCODE DNA (UHF):** reads arrive from the reader gateway (X13.4). EPC and TID come in plain; the AES authentication (TAM1 per ISO/IEC 29167-10) is done by the reader with a challenge, and the response is verified on the server with the diversified key. If a reader model cannot do TAM1, its reads count as "unauthenticated" (identification only), shown as such, and never alone enough to clear a mismatch.
- **Personalisation (writing keys to blank chips)** is done by the chip supplier or a DSCC encoding station:
  - DSCC exports an **encoding batch file** (UID list or count, diversification data, NDEF template, key ids), signed and encrypted for the supplier;
  - the supplier returns a **manifest** (UID, TID, batch, timestamp) that DSCC imports;
  - only imported, personalised tags can be issued.

### 0.4 Rules for all X13 work

- Master only. Reuse the X5.4 chassis protection (quota, sale code, freeze, `chassis.suspicious_attempt`), the X3.3 inspection checklists, the QR service, the notify catalogue, audit, RBAC (new permissions with the module attribute), and the settings registry.
- **No real keys in code, tests, fixtures, logs, docs or chat.** Logs show the UID only, never keys, PICC plaintext or CMACs of failed checks beyond the first 4 bytes.
- **Neutral to citizens:** a citizen never learns why a chip or plate check failed; officers see the full reason.
- Every verification is stored (who, where, when, what was read, result, reason) and is append-only.
- Values from settings: counter tolerance, alert recipients, tamper policy, freeze policy.
- Never weaken a test. Stop and ask for: real keys, hardware decisions, anything destructive.
- Docs: `docs/SECURITY.md` (key ceremony, rotation, incident steps), `docs/HARDWARE.md` (new: chips, housings, readers, supplier steps), ADRs, `MANUALS.md` (manufacturer, inspector, plate desk), `CHANGELOG [X13.n]`, TODO, STATUS, CONTEXT_CLAUDE.

---

## X13.1 — Tag security core ★

**Goal.** One backend app, `apps/tags`, that knows every DSCC chip, its keys (by reference), its binding, and verifies taps and reads, plus a simulator that produces valid and invalid taps for development, tests and demos.

**In:**
1. **Models** (reversible migrations):
   - `TagBatch` (kind CHASSIS_CHIP / PLATE_NFC / PLATE_UHF / BODY_UHF, supplier, quantity, key id, status ORDERED/ENCODED/RECEIVED/CLOSED, files);
   - `Tag` (kind, UID or TID, EPC for UHF, batch, status BLANK/PERSONALISED/ISSUED/INSTALLED/BOUND/BLOCKED/RETIRED, last counter, tamper state, bound object: chassis or plate, bound at);
   - `TagEvent` (append-only: issue, install, bind, verify-ok, verify-fail with reason, tamper-open, block, unblock).
2. **Key service** (`tags/keys.py`):
   - master keys loaded from settings or env by key id;
   - diversification (AN10922);
   - SUN decryption and CMAC check (AN12196), with UCODE DNA TAM1 verification as an interface plus a test-vector implementation;
   - the `cryptography` library only (it is already a dependency; check). No home-made AES.
3. **Verification engine:** `verify_nfc(url_or_params, context)` and `verify_uhf(read, context)` return a `TagCheck`: tag, authentic yes/no, counter ok, tamper, bound object, and a **match result against the context** (expected chassis, plate or registration). Each check is recorded.
4. **Simulator** (`tags/simulator.py` and `manage.py tag_sim`):
   - creates test batches with test keys;
   - "taps" a tag (next counter, correct CMAC), and produces bad taps on purpose (wrong CMAC, replayed counter, tamper open, unknown UID);
   - powers tests, the demo and the officer app before hardware exists.

   It is refused in production settings unless `TAG_SIMULATOR_ENABLED=true` (demo VM only).
5. **Supplier files:** export an encoding batch (signed and encrypted; format documented in `docs/HARDWARE.md`); import a manifest (validate the signature, UIDs and count; idempotent).
6. **Permissions:** `tags.view`, `tags.manage_batches`, `tags.block`. Admin screens: batches, tags (search by UID or bound object), events, block and unblock with a reason.
7. **Settings:** `TAG_COUNTER_MAX_JUMP` (a large jump is suspicious, default 1000), `TAG_TAMPER_POLICY` (FAIL / WARN, default FAIL), `TAG_ALERT_ROLES`.

**Tests:**
- AN12196 test vectors (decrypt and CMAC exactly).
- Diversification vectors (AN10922).
- Replay refused; counter jump flagged.
- Tamper handling per policy.
- Unknown UID; blocked tag.
- Simulator round trip.
- Manifest import validation.
- Keys never in logs (capture logs).
- Permission tests.

**Independent review:** `phase-reviewer` on `Refs: X13.1`, with a focus on the crypto code against the NXP application notes, key handling and logging.

---

## X13.2 — Chassis chips ★

**Goal.** For every approved e-rickshaw, DSCC issues one chassis chip, optionally with a DSCC-assigned chassis number. The manufacturer installs it. At the fitness inspection, the inspector proves that the vehicle's chip is the one issued with that chassis number.

**In:**
1. **Issue with the model quota** (X5.2/X5.3 quota):
   - when a model licence (quota N) is issued or increased, DSCC creates a **chip allocation** for the manufacturer;
   - setting `CHASSIS_NUMBER_ASSIGNED_BY_DSCC` (default true): DSCC generates the N chassis numbers from the pattern setting `CHASSIS_NUMBER_PATTERN` (e.g. `{MFR}-{MODEL}-{YYYY}-{SEQ:6}`) and binds each to one PERSONALISED chassis chip from stock;
   - when the setting is false, the manufacturer supplies its own chassis numbers at installation, and the chip is bound then;
   - the allocation PDF (chip UID ↔ chassis number list, with a QR per row) and a **handover record** signed by both sides in the officer portal.
2. **Manufacturer portal:**
   - the chip allocations;
   - "install": tap or scan the chip with the manufacturer's phone or a USB NFC reader on the encoding PC, enter or confirm the chassis number, take a photo of the plate with the chip;
   - the system verifies the first tap and marks the tag INSTALLED and the chassis HAS_CHIP;
   - chassis batch creation (X5.4) refuses chassis without an installed chip when `CHASSIS_CHIP_REQUIRED` is on (default on for new models after a cut-over date setting);
   - damaged or lost chips: a replacement request, approved by DSCC with a reason; the old chip is BLOCKED.
3. **Sale and registration (X5.4 flow unchanged):** the sale code still unlocks the citizen's Form-1. The chip adds proof at inspection.
4. **Fitness inspection:**
   - a new checklist item "চেসিস চিপ যাচাই" (chassis chip check), required when the chassis has a chip;
   - the inspector taps the chip with the officer app (M7.1) or uses the simulator in development;
   - **pass** only when: the chip is authentic, the counter is fresh, the tamper loop is closed, and the chip is bound to **this** chassis number, which is **this** application's chassis;
   - **fail** → the inspection fails, the chassis is frozen (X5.4 freeze), and `chassis.chip_mismatch` alerts DSCC chassis officers and Police;
   - the result and the raw check are on the inspection record and the Blue Book.
5. **Later checks:** any officer can tap the chip from the vehicle profile ("চিপ যাচাই", check chip) at any time, for example at a roadside check.

**Tests:**
- Allocation with and without DSCC numbers, and the quota limit.
- Install flow (a valid tap binds; a second install is refused).
- Chassis batch refused without a chip when required.
- Inspection pass and each fail reason (foreign chip, cloned, replay, tamper, unbound) with the freeze and alerts.
- Replacement flow.
- Citizen sees only "পরিদর্শনে সমস্যা, অফিসে যোগাযোগ করুন" (a problem at inspection, contact the office).
- e2e with the simulator: manufacturer installs → citizen applies → inspector checks → pass; then a swapped chip → fail and freeze.

---

## X13.3 — Smart plates

**Goal.** Every plate made after the cut-over carries QR + NFC + UHF and is bound to its registration at issuance. A plate put on the wrong vehicle, or a copied plate, is caught by any check.

**In:**
1. **Plate production order:** at issuance (or at handover, per setting `PLATE_BIND_AT`), the system creates a plate order:
   - registration number, the QR token URL to print;
   - the NFC and UHF tags drawn from personalised stock;
   - for the plate vendor: a print file (number, QR) and the tag IDs to laminate.

   When the plate arrives, the plate desk scans the plate QR and taps its NFC (and reads its UHF with a handheld), and the system binds the three to the registration (plate P). Optional `BODY_TAG_REQUIRED`: a body sticker tag bound too.
2. **Handover:**
   - the plate desk fits or witnesses the plate on the vehicle;
   - one **three-way check** (plate QR, plate NFC, chassis chip) must pass before the handover code (existing W/X handover) is accepted;
   - a photo is stored.
3. **Checks anywhere** (officer app or portal, via the verification engine):
   - **QR only** (any phone camera): shows the registration and warns "RFID যাচাই হয়নি" (RFID not checked);
   - **QR + plate NFC:** proves the plate is genuine and unmoved (tamper closed);
   - **QR + plate NFC + chassis chip:** proves the plate belongs to this vehicle.

   The result screen states which level was reached. Each mismatch has a reason and an alert.
4. **Replacement plates** (damage, loss — the existing duplicate-plate service): the old tags are BLOCKED on approval, and the new plate gets new tags.
5. **Older plates without chips:** shown as "পুরোনো প্লেট" (old plate, no chip). Setting `SMART_PLATE_DEADLINE` lists vehicles to call in for replacement.

**Tests:**
- Binding (all three, re-binding refused).
- The handover gate.
- Check levels and each mismatch (a plate from another registration, a cloned NFC, tamper open, a blocked plate).
- Duplicate plate blocks the old tags.
- Older plates path.
- e2e with the simulator.

---

## X13.4 — UHF reader gateway and checkpoints

**Goal.** UHF readers (handheld Android UHF readers for Police, fixed readers at garages, depots or road points) send reads to the system. Vehicles with problems are flagged automatically.

**In:**
1. **Reader registry:** reader id, type HANDHELD/FIXED, location (map pin, ward), owner organisation, **API credential** (one per reader, rotated by admin; HMAC-signed requests with a timestamp, refused if older than 60 s), status.
2. **Ingest API:** `POST /api/v1/tags/reads/` (batch of EPC, TID, optional TAM1 challenge and response, RSSI, antenna, time):
   - rate limited;
   - stored, and verified through the engine with authenticated and unauthenticated reads marked;
   - each read resolved to plate → registration.
3. **Rules on each read** (settings, all on by default):
   - unknown or blocked tag;
   - registration suspended, cancelled or expired;
   - fitness expired;
   - unpaid fines over `ENF_READ_ALERT_MIN_DUE`;
   - plate tag read without the body tag where both are required (moved plate);
   - same tag seen at two readers too far apart for the time between them (clone).

   Hits create **watch events** for Police (a list with map, filter, acknowledge, and "file case" which opens the existing case filing).
4. **Reader simulator** (`manage.py reader_sim`) to replay reads for demos.
5. **`docs/HARDWARE.md`:** reader requirements (Gen2v2, TAM1 support for UCODE DNA, network, power), installation and calibration notes. No vendor lock-in: an adapter interface, plus one generic HTTP adapter.

**Tests:** HMAC auth (old timestamp, wrong key), rate limit, each rule, clone-by-distance, watch-event permissions and zone scope, simulator.

---

## X13.5 — Reports, alerts, manuals, end to end

**In:**
- **Reports:**
  - chips issued, installed and verified per manufacturer and model (against quota);
  - plates bound and older plates remaining;
  - mismatches and blocked tags (trend, by zone);
  - reader activity and watch events.
- **Notifications:** `chassis.chip_mismatch`, `plate.mismatch`, `tag.clone_suspected`, `tag.tamper_open`, `watch.hit` (in-app, email; SMS for Police duty officers per setting).
- **Manuals:** manufacturer (allocations, install), plate desk (bind, handover), inspector (chip check), police (watch list, handheld).
- **Full e2e with the simulator,** both styles (if X12 is built).
- **If real chips have arrived:** a **hardware acceptance test** script (10 chips per kind: personalisation manifest import, tap, tamper, replay) with results in `docs/reports/hardware-acceptance.md`.
- `/phase-done X13`, `/audit-phase X13`.

---

## 1. What the human must arrange (not the AI)

1. **Chips:**
   - NTAG 424 DNA TagTamper in on-metal, tamper-evident housings for chassis plates and for laminating into number plates;
   - UCODE DNA destructible inlays for the plates (and windscreen or body stickers if used).

   Ask suppliers for personalisation (key loading) under NDA using DSCC's encoding batch files.
2. **A plate maker** able to laminate an NFC and a UHF inlay into retro-reflective aluminium plates without detuning them (on-metal designs). Ask for read-range test results on a mounted plate.
3. **Readers:**
   - NFC Android phones for inspectors and police (most mid-range phones have NFC);
   - UHF handhelds that support Gen2v2 / TAM1 (check with the supplier) for police;
   - fixed UHF readers where wanted.
4. **Key ceremony:** generate the master keys on an offline machine with two DSCC officers present; store them in an HSM or a sealed secrets file; write down the key ids. The AI never sees the keys.
5. **Legal:** the plate format and RFID must be acceptable to DSCC's legal team and coordinated with the Police (and BRTA if they ask). Record the decision.
