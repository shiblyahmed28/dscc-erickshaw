# Phase M pack (DSCC Officer app) — install

**Update of 7 Dec 2026:** replace the whole `mobileapp/` folder and `.kilo/commands/` with this pack's copies (nothing was built yet, so nothing is lost). New: M5.1 (live server), officer-only rule, HTTPS rules.

This pack replaces the earlier mobile pack (`dscc-revision-M-pack.zip`, 29 Nov). That pack was never used; if you unzipped it, delete these before you continue:

- `mobileapp/`
- `docs/prompts/M*.md`
- `_merge/`
- `README_M.md`

Do **not** delete your `.claude/` folder. This pack does not touch it.

## Contents

- `mobileapp/`: the documents, `TODO.md` (memory) and `docs/prompts/` (11 prompts). Flutter creates the app in this same folder in M0.1.
- `.kilo/commands/`: the Kilo Code commands `/m-where`, `/m-subphase`, `/m-check` and `/m-audit`.

## Install

```bash
cd ~/path/to/dscc-erickshaw        # Revision X finished, on master
git status                         # clean
unzip -o ~/Downloads/dscc-mobile-M-pack.zip -d .
git add mobileapp .kilo README_MOBILE.md
git commit -m "docs(mobile): add Phase M pack" -m "Refs: M"
```

Then read `mobileapp/INSTRUCTIONS.md` and start with `/m-where` in Kilo Code.

## Before you start

Phase M expects Revision X **and X10.1–X10.7** to be finished (roles reorganised in X10.1, ports from `.env` in X10.2, starter data in X10.4), and M5.1 needs the system deployed on the VM (X10.6), with these in place:
- the licence QR (X3.1)
- cases and fines with payer rules (X4.1)
- the offence master (X1.3)

If you start earlier, the scan and profile parts work for vehicles and owners. The case and licence parts will wait for X.
