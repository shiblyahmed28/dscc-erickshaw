# HARDWARE.md — chips, plates and readers (X13)

What the system expects from the physical side. The software is built and tested with a simulator (`manage.py tag_sim`); the first real chips are checked in the hardware acceptance test (X13.5). Keys are never in this file: see `docs/SECURITY.md` "X13.1 Tag keys".

## 1. The four kinds of tag

| Kind (`TagKind`) | Where | Chip | Read by | Proof |
| --- | --- | --- | --- | --- |
| `CHASSIS_CHIP` | inside the chassis, at the chassis number | NXP NTAG 424 DNA (NFC, ISO 14443-4) | a phone's NFC, or a USB reader | secure dynamic messaging (SDM): a changing signed address |
| `PLATE_NFC` | the number plate, behind the face | NTAG 424 DNA, anti-metal inlay | a phone's NFC | SDM, with the tamper loop (TT variant) where the plate has one |
| `PLATE_UHF` | the number plate | EPC Gen2 with a cryptographic suite (TAM1) | a UHF reader at a gate | a challenge and its AES answer |
| `BODY_UHF` | a sticker on the body | the same UHF chip | a UHF reader | the same |

The 7-byte UID of an NFC chip (the 12-byte TID of a UHF chip) is the chip's identity. It is public; it proves nothing alone.

## 2. What is written on an NFC chip

One NDEF URL record, with these fields filled in by the chip at every tap:

```
https://<host>/t/<chassis|plate>?k=<key id>&p=<32 hex>&s=<2 letters>&m=<16 hex>
```

- `k` the key id (rotation); `p` the encrypted UID and tap counter; `s` the tamper state (two letters, the permanent and the current state: `C` closed, `O` open, `I` not measured; any `O` means the loop was cut); `m` the MAC over the text from `s` to `m=`.
- The file key of each chip is derived from the master key and the UID, so nothing on one chip opens another.
- The counter is 3 bytes and counts every tap. A chip that is tapped far from the server runs ahead; the server accepts a forward jump (and flags a large one).

## 3. Orders and supplier steps

1. DSCC orders a batch on the Tags page (kind, supplier, key id, quantity or known UIDs). Nothing secret is stored in the batch.
2. **Export** the encoding file: an AES-256-GCM encrypted JSON (key derived from the supplier secret; the header is authenticated). It holds the batch, the kind, the blank UIDs, the NDEF template, the SDM layout and the diversification recipe (AN10922 with the application id and the system id of the kind). **It holds no key.** The chip keys reach the supplier's tool through the key ceremony (`docs/SECURITY.md`), by a human, never through the file. The batch is now "with the supplier".
3. The supplier encodes the chips with their tool, tests each tap, and returns a signed **manifest** (HMAC-SHA256 with the supplier secret): one line per chip with its UID.
4. DSCC **imports** the manifest on the same page. A chip not in the manifest does not exist for the system; a manifest imported twice changes nothing. The batch is "received", and each chip is "personalised".
5. Close the batch when the physical count is checked.

The supplier gets: its supplier secret (by a separate channel), the encoding file, the NDEF template. The supplier never gets: the master keys, the key file, any other supplier's secret.

## 4. Readers

- **Phone (NFC).** Any NFC phone that reads an NDEF URL opens the address in the browser; an inspector who is signed in sees the check. A citizen who taps sees a neutral page, never why a check failed.
- **USB or Bluetooth NFC reader** at a counter: reads the same URL and the page checks it.
- **UHF reader** at a gate or a handheld: sends the TID, the EPC and the challenge answer to `POST /api/v1/tags/verify/uhf/`. A reader that cannot do the challenge gives IDENTIFIED only, never PASS.
- Readers are read-only. Nothing on the road writes to a chip.

## 5. The simulator

`python manage.py tag_sim batch|list|tap|read [--bad MODE] [--verify]` (development and demonstration only; refused when `TAG_SIMULATOR_ENABLED` is off). It builds a batch through the real export, sign and import steps, then makes taps exactly as a chip would, good or bad: `wrong_cmac`, `replay`, `backwards`, `tamper_open`, `jump`, `unknown_uid`, `foreign_key` (a tap with a key id that is not ours) and, for UHF, `wrong_answer`, `no_tam`. Use it to see each outcome on the Tags page's History and "Check a tap".

## 6. Not decided here

Housing of the plate chip, the plate material, the reader model and the exact UHF framing (ISO 29167-10) are decided with the supplier in the hardware acceptance test (X13.5). The UHF challenge in X13.1 is a documented test scheme, not the final framing.

## 7. Chassis chips: allocation, installing and the inspection (X13.2)

1. **Allocation.** On the Tags page, "Chip allocations" → "New allocation": the manufacturer, one of its models, a quantity. The quantity cannot exceed the places left in that model's licence quota, and the chips must be in stock (personalised, unbound). With the setting "DSCC assigns the chassis numbers" on, each chip gets a chassis number from the pattern; otherwise the manufacturer gives it at the install. The allocation sheet (PDF) lists chip UID, chassis number and a QR per row.
2. **Hand-over.** DSCC presses "Hand over" (the chips leave stock); the manufacturer presses "Sign for these chips" in its portal (Chassis chips). Both signatures are on the sheet. Nothing can be installed before the manufacturer has signed.
3. **Installing.** The manufacturer fixes the chip to the chassis plate, taps it with an NFC phone or a USB NFC reader (the address it shows is pasted in the box), gives the chassis number if DSCC did not, and attaches a photo of the plate with the chip. The first tap is checked: a chip that fails is not installed. A chip is installed once.
4. **Entering the chassis.** When the manufacturer enters the chassis with that number, the chip is tied to the chassis. From the date in "Date from which chips are required", a model approved on or after it cannot enter a chassis without an installed chip.
5. **Replacing a chip.** A damaged or lost chip: "Replace" with the reason; DSCC approves with a reason (the old chip is blocked and a new chip is issued for the same chassis number, to be installed) or rejects.
6. **At the fitness inspection** the inspector taps the chassis chip on the inspection screen. A genuine chip of this chassis passes; any other result (a chip DSCC never registered, another chassis's chip, a cloned chip, an open tamper loop, a chip fixed to nothing) fails the inspection, freezes the chassis and alerts DSCC and the Police. The owner is told only that a problem was found and to contact the office.
7. **On the road** any officer with the right can tap the chip from the vehicle profile ("চিপ যাচাই"); a failure alerts but freezes nothing.
8. **Simulator.** With `TAG_SIMULATOR_ENABLED`, the Tags page's simulator endpoint and `tag_sim` make chips and taps; `tag_sim tap <uid> --bad unknown_uid` is the "foreign chip", a good tap of another chassis's chip is the "swapped chip".

## 8. Smart plates: ordering, arrival, fitting (X13.3)

1. **Ordering.** When a registration is issued (or at the handover, by the setting "Bind plates at") the desk's order draws one plate NFC chip, one plate UHF tag and, if the setting asks, one body UHF sticker from the personalised stock. The maker's print file (a PDF with the QR and the tag UIDs) is sent to the plate maker. Without stock nothing is drawn: order again when stock arrives.
2. **Arrival.** The desk opens "Smart plates" → the order → "Bind the arrived plate": scan the plate's QR, tap its NFC chip, read its UHF tag. If any of the three is not the one ordered, nothing is bound and the plate goes back to the maker.
3. **Fitting.** Fit the plate, then "Fit and check": QR, NFC tap, the chassis chip tap if the chassis has a chip, and a photo of the fitted plate. All must agree; otherwise the plate stays "Bound" and the CRO is alerted. The handover of the vehicle waits for this check.
4. **Old plates.** The list of registrations without a chipped plate (oldest first), with the deadline flag from "Smart plate deadline". A lost or damaged plate: the duplicate plate flow blocks the old tags and orders new ones.
5. **A QR alone** proves nothing about the plate: the check always says "RFID was not checked" at that level.

## 9. UHF readers (X13.4)

The system is vendor-neutral: any reader that can send an HTTPS request, or sits behind a small gateway that does, can be used. Nothing here names a make.

1. **Reader class.** EPC Gen2 v2 (ISO/IEC 18000-63) readers that can run the **TAM1 authentication** command and read the TID, because the plate and body tags are UCODE DNA (the X13.1 proof needs the reader or its gateway to send the challenge and carry back the tag's answer). A reader that can only read EPC and TID still works, but every read is "not proven" on the watch list.
2. **Two kinds.** *Handheld* (an officer's patrol, a mobile phone or rugged terminal with a GPS fix sent with each read) and *Fixed* (a garage gate or a road checkpoint; its latitude and longitude are entered when it is registered, because a fixed reader has no GPS of its own).
3. **Network.** HTTPS to the API (`POST /api/v1/tags/reads/`), with the three signing headers. The reader's clock must be right to within a minute (use NTP); a request older than the allowed age is refused. A reader that is offline may keep its reads and send them later (each batch is signed when it is sent, and every read carries its own time).
4. **Power and housing.** A fixed reader needs mains or a protected battery, a weatherproof housing and an antenna that covers one lane; mount it where the plate passes at no more than the speed of the setting for that site.
5. **Installation and calibration.** Register the reader, copy its credential into it once, then walk a test tag past it at the real distance and angle and set the read power so one plate is read once per pass and the next lane's plates are not. Check the watch list: a test tag must show as "proven".
6. **Replacement.** A broken or stolen reader is disabled in the registry; its replacement gets a new credential.

## 10. The acceptance test when real chips arrive (X13.5)

No real chip has been tested by this build; everything so far ran on the software simulator. When the first delivery arrives, a person (not the AI) runs this test and writes the result in `docs/reports/hardware-acceptance.md`:

1. **Ten chips of each kind** (chassis chip, plate NFC, plate UHF, body UHF): import the supplier's personalisation manifest (`Tags and chips → Batches`) and check that every UID is found and personalised.
2. **Tap or read each chip** with the real phone or reader: the first tap is accepted; a second tap with a higher counter is accepted; the same URL again is refused as a replay.
3. **Tamper:** open the tamper loop of two chassis chips and tap: the reading must say open, and the inspection must fail.
4. **Clone:** change one byte of the MAC in a URL (a phone can edit the text): refused as a wrong answer, and the chip is blocked or flagged by the setting.
5. **UHF:** read a plate tag with a reader that supports TAM1 (a proven read), then with one that cannot (shown as not proven on the watch list).
6. **Distance and angle** for the fixed reader (HARDWARE §9), with the plate mounted on the vehicle.

Record for each chip: UID, the date, the device, the result. Any chip that fails goes back to the supplier; none is issued before its row says it passed.
