# RD2.1 — Scaffold, flavors, theme, languages, phone sign-in, role choice

> Ride phase RD2 (app) · Model: **Sonnet 5.5** · Depends on: RD1.2 · Spec: §3.1, §7.4, §11.1 (shared screens), §10 (auth, me, config).

## Read first
- `rideapp/AGENTS.md`, `STATUS.md`, `TODO.md`
- `docs/RIDE_SPEC.md` (all once)
- `docs/mockups/ride-app-mockup.html` (screens 1–2 and the colours)
- `mobileapp/` (for the existing patterns: api client, flavors, l10n; copy patterns, not code that names officers or citizens)

## In
1. **`flutter create`:**
   - `rideapp/` with org `bd.gov.dscc`, app id `bd.gov.dscc.ride`, name "ই-রিকশা যাত্রা" (English "DSCC Ride");
   - Android minSdk 23 and iOS 13;
   - flavors `local` (http://10.0.2.2:8080 or the laptop IP, set by `--dart-define`) and `live` (https://spectrumbd.net/erickshaw);
   - a `Makefile` target `ride-check` at the repo root.
2. **Theme** from the mockup: deep green `#145C48`, warm off-white `#F6F5F1`, amber `#C98A1B` for alerts, red `#B3261E` for danger, Noto Sans Bengali / Hind Siliguri bundled. Large type scale: body 16, fare 34+. 48 dp targets. Shared widgets:
   - `BigButton`, `OutlineButton`;
   - `FareText` (formats from server numbers only);
   - `InfoCard`, `StatusChip`, `LoadingView`, `ErrorView` (with retry), `EmptyView`.
3. **Languages:** bn (default) and en with `.arb` files; switch on the first screen and in the profile; Bangla digits.
4. **Core:**
   - `ApiClient` (dio, base URL by flavor, ride token header, 401 → refresh once → retry, errors mapped to bn/en messages from the server's `code`);
   - `AuthRepository` (OTP start/verify/refresh/logout, device id);
   - secure storage;
   - `ConfigRepository` (`/ride/config`: min version → a blocking "Please update" screen; announcement banner).
5. **Screens:**
   - Language → "আমি যাত্রী / আমি চালক" (two big cards with pictures);
   - Mobile number (Bangladesh format, Bangla digits accepted) → Code (6 boxes, auto-read on Android if available, resend after 60 s);
   - Name (rider) → into the role's home placeholder.

   A driver goes to the onboarding placeholder (built in RD2.3).
6. **Router** with guards: not signed in → sign-in; driver not approved → onboarding status.
7. **Sign out**, and "sign in on this phone only" handling: a refresh-reuse error → sign out with a kind message.

## Not in this sub-phase
Maps, trips, onboarding steps, push.

## Tests
- Unit: ApiClient refresh/retry, error mapping, AuthRepository, ConfigRepository (min version).
- Widget: every screen at 360×640 and text scale 2.0; the code-box input; Bangla digits accepted in the mobile field.
- `flutter analyze` with no issues.

## Verify
`make ride-check`

## Phone test (📱)
Run the `local` flavor on a phone on the same Wi-Fi as the laptop stack. Sign in as a new rider with your own mobile (SMS arrives), close the app, open it again, and you are still signed in.

Commit: `feat(rideapp): scaffold, theme, languages and phone sign-in`, footer `Refs: RD2.1`.
