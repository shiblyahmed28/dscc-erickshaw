# RD2.6 — Accessibility, low-end phones, store texts, privacy notice, release builds, field test

> Ride phase RD2 · Model: **Sonnet 5.5** · Then `/r-audit RD2` · Depends on: RD2.1–RD2.5 · Spec: §11.1 (accessibility), §12, §13.

## In
1. **Accessibility pass:**
   - every screen at text scale 1.0, 1.5 and 2.0 and on 360×640;
   - TalkBack and VoiceOver labels on every button and icon;
   - contrast ≥ 4.5:1;
   - no meaning shown by colour alone;
   - tap targets ≥ 48 dp.
2. **Low-end phones:**
   - profile on a 2 GB Android phone;
   - cold start under 3 s;
   - map tile caching;
   - no jank on the offer card;
   - APK size reported (split per ABI).
3. **Privacy:**
   - an in-app privacy notice (bn/en) from the server text;
   - account delete in the profile (confirm, then the server anonymises);
   - the location disclosure screens match the store policies (Google Play's prominent disclosure for background location).
4. **Store material** in `rideapp/store/`:
   - name, short and long description in bn and en (hiring a licensed e-rickshaw at the DSCC fare; never "ride-sharing"; never another company's name);
   - screenshots from the app on the demo data;
   - feature graphic;
   - data-safety answers;
   - a background-location justification text and video script.
5. **Release builds:**
   - Android: an app bundle and APK signed with a keystore **the human creates** (instructions in `rideapp/RELEASE.md`; never commit it);
   - iOS: an archive for TestFlight (instructions; signing by the human);
   - version code and name; `RIDE_APP_MIN_VERSION` explained.
6. **Field test script** `rideapp/FIELD_TEST.md`:
   - 10 trips across 3 zones with 2 drivers and 2 riders;
   - a pre-booking;
   - an SOS drill;
   - a complaint that becomes an enforcement case;
   - a check that the officer live map and reports match.

   The human fills in the results table.

## Tests
- Golden or widget tests for the key screens at text scale 2.0.
- `flutter analyze` clean; all tests green.
- A release build succeeds for Android in CI (`make ride-release-android` without signing secrets builds an unsigned bundle).

## Verify
`make ride-check` and `make ride-release-android`

## Phone test (📱)
The whole `FIELD_TEST.md`.

Commit: `chore(rideapp): accessibility, store material and release builds`, footer `Refs: RD2.6`. Then `/clear` and `/r-audit RD2`.
