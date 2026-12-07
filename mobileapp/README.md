# DSCC ই-রিকশা — mobile app (citizens and officers)

This is one Android app for the DSCC E-Rickshaw system, built with Flutter. It talks to the same web server as the citizen and officer portals, and people log in with the same accounts.

| Who | Can do in the app |
| --- | --- |
| **Citizen** (owner, driver, garage or factory applicant) | Sign up with an SMS or email code. See "আপনার করণীয়" (what you must do next). Apply for e-rickshaw registration, a driving licence or a garage/charging licence. Answer returns and book an inspection. Pay fees and fines (mock payment). Download the card, Blue Book, licences and receipts. Show a QR code. Open renewals. Reach every other web service through the in-app browser. |
| **Officer** (DSCC, Police, committee) | Scan the QR on a plate, card or licence, and see the profile with warnings. File a case and fine. Search. See your own cases. See your open tasks (they open in the officer portal). |

## Documents

| File | For |
| --- | --- |
| `INSTRUCTIONS.md` | **Start here**: how to build it with Claude Code, which model to use, the order of work |
| `LOCAL_TEST_MANUAL.md` | How to test on your Ubuntu laptop, with the emulator or a phone |
| `LIVE_TEST.md` | Testing against the VM (written in M6.1) |
| `DEMO.md` | Demo script (written in M5.1) |
| `INDEX_FILE.md` | All documents |

## Quick start (after M0.1)

```bash
make up                 # the DSCC stack (repo root)
make mobile-reverse     # phone or emulator reaches the laptop through USB
make mobile-run         # runs the local flavor
```

## Builds (after M5.1)

| Target | APK for |
| --- | --- |
| `make mobile-apk-local` | the laptop over USB (`adb reverse`) |
| `make mobile-apk-wifi IP=192.168.1.20` | the laptop over Wi-Fi |
| `make mobile-apk-live` | the live system at `https://spectrumbd.net/erickshaw/` |

APK files are written to `mobileapp/dist/`.
