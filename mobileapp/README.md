# DSCC অফিসার — officer mobile app (demonstration)

A simple Flutter app for the DSCC E-Rickshaw system. DSCC and Police officers sign in with **the same account as the officer web portal** (username, password and authenticator code), scan the QR on an e-rickshaw plate, registration card or driving licence, see the profile, and (if allowed) file a case and fine on the spot.

- What it does and does not do: `ABOUT.md`
- How to build it with an AI model in Kilo Code: `INSTRUCTIONS.md`
- All documents: `INDEX_FILE.md`

## 1. Status

See `STATUS.md`. Phases and checklists: `TODO.md`.

## 2. Tools to install on the laptop

| Tool | Why | Check |
| --- | --- | --- |
| Flutter SDK (latest stable) | build the app | `flutter --version`, `flutter doctor` |
| Android Studio (Android SDK, platform tools, an emulator image) | Android build and emulator | `flutter doctor` shows Android toolchain ✓ |
| A phone with USB debugging, or the emulator | run the app | `adb devices` |
| Docker stack of the DSCC system | the server | `make up` at the repo root |
| Xcode (only on a Mac, only for iPhone) | iOS build | optional |

Linux quick path: install Flutter with `snap install flutter --classic` or from flutter.dev, install Android Studio, open it once to install the SDK, then `flutter doctor --android-licenses`.

## 3. Run the server and the app (USB cable, easiest)

```bash
make up                                  # DSCC stack at the repo root
adb reverse tcp:8090 tcp:8090            # API through the officer port
adb reverse tcp:8081 tcp:8081            # Keycloak
make mobile-get
make mobile-run
```

In the app: Settings → Server → "USB cable" → Test connection → OK. With `adb reverse` the phone uses `localhost`, exactly like the laptop, so no server change is needed.

## 4. Run over Wi-Fi (phone and laptop on the same network)

1. Find the laptop IP: `hostname -I` (Linux) → for example `192.168.1.20`.
2. In `.env`, set `KEYCLOAK_EXTRA_ISSUERS=http://192.168.1.20:8081/realms/dscc` (added in M0.3), then `make up`.
3. In the app: Settings → Server → "Wi-Fi" → type the IP → Test connection.
4. Or build an APK with the IP inside: `make mobile-apk-wifi IP=192.168.1.20` (M4.1).

## 4b. Live server (after M5.1)

Build `make mobile-apk-live` and install it: the app talks to `https://spectrumbd.net/erickshaw/` (the VM). Officers use their accounts on the VM. Details: M5.1 and `docs/DEPLOY_VM_GUIDE.md`.

## 5. Make targets (repo root)

| Target | Does |
| --- | --- |
| `make mobile-get` | `flutter pub get` |
| `make mobile-check` | format check + `flutter analyze` + `flutter test` |
| `make mobile-run` | run on the connected phone or emulator |
| `make mobile-apk` | release APK (demo signing) |
| `make mobile-apk-wifi IP=…` | APK pointing at the laptop over Wi-Fi |
| `make mobile-apk-live` | APK pointing at the live server (M5.1) |

## 6. Accounts

Use the officer accounts you already have. They are in your `admin_credentials.md`, which stays on your laptop. Never paste passwords into the AI chat.
