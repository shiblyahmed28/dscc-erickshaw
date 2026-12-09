# Testing the mobile app on your Ubuntu laptop

"Localhost" means your laptop. The DSCC stack runs in Docker on the laptop, and the app runs on the **Android emulator** or on **your phone** connected to the laptop.

Commands are for Ubuntu 22.04/24.04. Run them yourself in a terminal; some need `sudo`. Never paste passwords into the AI chat.

## 1. Install Flutter (once)

```bash
sudo apt update
sudo apt install -y curl git unzip xz-utils zip libglu1-mesa openjdk-17-jdk
sudo snap install flutter --classic          # or the tar.xz from flutter.dev
flutter --version
flutter doctor
```

## 2. Install the Android SDK (once)

**Option A (easier): Android Studio**

1. Run `sudo snap install android-studio --classic`.
2. Open it once and finish the setup wizard. It installs the SDK, the platform tools and an emulator image.
3. In SDK Manager → SDK Tools, tick **Android SDK Command-line Tools**.

**Option B: command-line only**

```bash
mkdir -p ~/Android/Sdk/cmdline-tools && cd ~/Android/Sdk/cmdline-tools
# download "Command line tools only" for Linux from developer.android.com/studio, then:
unzip ~/Downloads/commandlinetools-linux-*.zip && mv cmdline-tools latest
echo 'export ANDROID_HOME=$HOME/Android/Sdk' >> ~/.bashrc
echo 'export PATH=$PATH:$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator' >> ~/.bashrc
source ~/.bashrc
sdkmanager "platform-tools" "platforms;android-35" "build-tools;35.0.0" "emulator" "system-images;android-35;google_apis;x86_64"
```

**Then, for both options:**

```bash
flutter config --android-sdk ~/Android/Sdk
flutter doctor --android-licenses       # answer y to all
flutter doctor                          # Android toolchain must show ✓
```

## 3. Allow the emulator to use hardware speed (once)

```bash
sudo apt install -y cpu-checker && kvm-ok          # should say "KVM acceleration can be used"
sudo usermod -aG kvm $USER                          # then log out and in again
sudo apt install -y scrcpy                          # shows your phone's screen on the laptop (very handy)
sudo apt install -y android-sdk-platform-tools-common   # udev rules so Ubuntu sees your phone
```

## 4. Use the emulator

```bash
avdmanager create avd -n dscc_phone -k "system-images;android-35;google_apis;x86_64" -d pixel_6
emulator -avd dscc_phone &           # or Android Studio → Device Manager → ▶
make mobile-devices                   # shows emulator-5554
```

- **Server addresses:** the emulator reaches the laptop as `10.0.2.2`. It is easier to run `make mobile-reverse`; then `localhost` inside the emulator is the laptop, exactly like a USB phone.
- **Camera for QR scans:** in the emulator's ⋯ → Camera, set the back camera to "Webcam0" and hold a printed QR to the webcam. Or use **"টোকেন লিখুন"** and type the token from the QR URL.

## 5. Use your phone over USB (best for camera and real feel)

1. On the phone: Settings → About phone → tap **Build number** 7 times. Then Settings → Developer options → turn on **USB debugging**.
2. Connect the USB cable and accept "Allow USB debugging" on the phone.
3. On the laptop:

```bash
make mobile-devices          # your phone is listed
make mobile-reverse          # phone's localhost:8080/8090/8081 → laptop (ports from .env)
make mobile-run              # builds and starts the local flavor on the phone
scrcpy &                     # optional: the phone screen in a laptop window
```

In the app, go to Settings → Server → **USB (adb reverse)** → Test connection, and expect **OK**.

## 6. Use your phone over Wi-Fi (no cable)

1. Put the phone and the laptop on the same Wi-Fi network.
2. Find the laptop's IP with `hostname -I`, for example `192.168.1.20`.
3. In the repo's `.env`, set these two, then run `make up`:
   - `KEYCLOAK_PUBLIC_URL=http://192.168.1.20:8081` (the sign-in server pins its own address, so it must be the one the phone can reach; the web portals follow it);
   - add the IP to `DJANGO_ALLOWED_HOSTS`, for example `localhost,127.0.0.1,backend,192.168.1.20`.
4. Run `sudo ufw allow from 192.168.1.0/24 to any port 8080,8090,8081 proto tcp` if the firewall is on.
5. In the app, go to Settings → Server → **Wi-Fi**, type the IP, and press Test connection.
6. Undo step 3 when you are done.

`KEYCLOAK_EXTRA_ISSUERS` (development only) lets the server also accept sign-ins issued under a second address, if you run the sign-in server that way.

## 7. Accounts and test data

| Who | Where to get it |
| --- | --- |
| Officers (police case officer, DSCC officer) | your `admin_credentials.md` or the users from the starter data; set up the authenticator app on your phone at first web login |
| Citizen | the starter data's demo citizens, or create a new one in the app (the code comes by SMS if the SMS key is set, otherwise open Mailpit at the address in `README.md`) |
| QR codes to scan | officer web portal → a vehicle → registration card or plate PDF; show it on the laptop screen or print it |
| Free chassis and sale codes | the starter data sheet (`backups/demo-sheet.md` or the X9.2 output) |

Type passwords on the phone yourself. Never paste them into the AI chat.

## 8. Install an APK without the cable workflow

```bash
make mobile-apk-local                          # or mobile-apk-wifi IP=…
adb install -r mobileapp/dist/<file>.apk       # phone connected by USB
```

Or copy the APK to the phone (Telegram, Google Drive, USB) and open it. Allow "install unknown apps" for that file manager once.

## 9. Full manual test checklist (M5.1)

Tick each line in `mobileapp/TODO.md` under the sub-phase it belongs to.

**Officer** (phone, police case officer)

- [ ] Login with password and authenticator code; the app stays logged in after closing.
- [ ] Scan a plate QR: the profile opens; the warnings are right; the owner link works.
- [ ] Scan a driving licence QR: the licence profile opens.
- [ ] File a case with one photo: you get the case number; it appears in the officer web portal.
- [ ] Search by registration number (Bangla digits), by NID and by mobile.
- [ ] My cases shows the case; after the citizen pays, it shows as paid.
- [ ] Tasks: one task opens in the officer portal inside the app.
- [ ] Logout.

**Citizen** (second phone or the emulator)

- [ ] Sign up with a new mobile number, using the SMS or email code.
- [ ] The home page shows "আপনার করণীয়".
- [ ] Apply for an e-rickshaw registration with a free chassis and its sale code, take photos of the documents, pay the fees (mock), and submit. The application appears in the officer web inbox.
- [ ] An officer returns it on the web: the app shows it in "আপনার করণীয়"; answer with a new photo.
- [ ] Book the inspection slot.
- [ ] Pay the fine from the officer test.
- [ ] Download a receipt PDF and open it.
- [ ] My vehicles and licences: card, Blue Book and QR. Scan the citizen's QR with the officer app.
- [ ] Driving licence application up to the learner permit.
- [ ] Garage application with "আমার অবস্থান নিন" (use my location).
- [ ] Other services open in the in-app browser, already signed in.
- [ ] English switch; large system font (Settings → Display → Font size) has no cut-off text.
- [ ] Airplane mode: a clear "ইন্টারনেট নেই" message; "my vehicles" still shows from the cache.

## 10. Logs, screenshots and bug reports

```bash
make mobile-logs                                   # app logs (adb logcat -s flutter)
adb exec-out screencap -p > shot.png               # screenshot from the phone
docker compose logs -f backend | grep -i mobile    # server side
```

For a bug, give Claude Code the screenshot, the steps, what you expected and the relevant log lines (remove anything secret).

## 11. Common problems

| Problem | Fix |
| --- | --- |
| `flutter doctor`: Android licenses not accepted | `flutter doctor --android-licenses` |
| Phone not listed by `adb devices` | other USB cable or port; accept the prompt on the phone; `adb kill-server && adb start-server`; udev package from §3 |
| "unauthorized" in `adb devices` | revoke USB debugging authorisations on the phone, reconnect, accept |
| Test connection fails over USB | run `make mobile-reverse` again (it resets when the cable is unplugged); is `make up` running? |
| Test connection fails over Wi-Fi | same network? laptop IP changed? firewall (§6)? `KEYCLOAK_EXTRA_ISSUERS` set and stack restarted? |
| Login page says "invalid redirect_uri" | run `make kc-config`; check the client in the Keycloak admin (M0.3) |
| Login page does not open over Wi-Fi | Keycloak hostname fixed to localhost: see M0.3 notes in `mobileapp/DECISIONS.md` |
| "Invalid token issuer" after login | the issuer in Server settings differs from Keycloak's: use the preset, or add the IP to `KEYCLOAK_EXTRA_ISSUERS` |
| Emulator very slow | KVM (§3); close other heavy apps; use an x86_64 image |
| Camera black in the emulator | set the camera to Webcam0, or use "টোকেন লিখুন" |
| APK won't install | uninstall the old app first if it was signed with another key: `adb uninstall bd.gov.dscc.erickshaw` |
