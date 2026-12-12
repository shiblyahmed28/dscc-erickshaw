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
