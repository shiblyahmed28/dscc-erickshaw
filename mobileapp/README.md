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

## Builds

| Target | APK for |
| --- | --- |
| `make mobile-apk-local` | the laptop over USB (`adb reverse`) |
| `make mobile-apk-wifi IP=192.168.1.20` | the laptop over Wi-Fi |
| `make mobile-apk-live` | the live system at `https://spectrumbd.net/erickshaw/` |

APK files are written to `mobileapp/dist/` (git-ignored), with the version and the date in the name. The demo: [`DEMO.md`](DEMO.md).

## Signing

Without a key the build warns and signs with the debug key: fine for a test on your own phone, not for giving the app to others (a later version signed with another key cannot replace it).

Make the release key once, on the laptop, and type the passwords yourself:

```bash
keytool -genkeypair -v -keystore mobileapp/android/dscc-release.jks -alias dscc -keyalg RSA -keysize 4096 -validity 10000
```

Then write `mobileapp/android/key.properties`:

```properties
storeFile=dscc-release.jks
storePassword=<the password you typed>
keyAlias=dscc
keyPassword=<the password you typed>
```

Both files are git-ignored. Keep a copy of the keystore and the password in a safe place: without them the app cannot be updated.

## Live server

```bash
bash mobileapp/tool/live_check.sh     # read-only, no sign-in
make mobile-apk-live
```

The script says for each failed line what is missing. The person who runs the server does this on it:

| Failed line | On the server |
| --- | --- |
| an address answers 404 | upgrade to the current version (`../DEPLOY.md` §7) |
| sign-in page of a client | run the `keycloak-config` service again (`../DEPLOY.md` §21) |
| sign-in address | `KEYCLOAK_PUBLIC_URL` in `.env.prod` |
| certificate chain | nginx serves `fullchain.pem` |
| server clock | `timedatectl set-ntp true`; `timedatectl` then says "System clock synchronized: yes" |

Then the test with two phones: [`LIVE_TEST.md`](LIVE_TEST.md).

## Icon and splash

They come from `docs/images/logo.png` through `assets/icon/`. After a change: `dart run flutter_launcher_icons` and `dart run flutter_native_splash:create` in `mobileapp/`.
