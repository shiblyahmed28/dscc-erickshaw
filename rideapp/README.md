# DSCC Ride (ই-রিকশা যাত্রা)

A separate Android and iOS app for hiring a licensed e-rickshaw in Dhaka South at the fare set by DSCC, plus a Ride section in the officer web portal where DSCC configures and monitors it. See `docs/RIDE_SPEC.md`.

## Build order

| Step | Where | Prompt | Model | After |
| --- | --- | --- | --- | --- |
| 1 | server + web (`master`) | `docs/prompts/RD1.1-ride-core-tariff-settings.md` | Opus | `/subphase RD1.1`, then `/clear` + check |
| 2 | server + web | `RD1.2-ride-accounts-driver-onboarding.md` | Opus | same |
| 3 | server + web | `RD1.3-ride-dispatch-trips-realtime.md` | Opus | same |
| 4 | server + web | `RD1.4-ride-safety-ratings-complaints.md` | Sonnet | same |
| 5 | server + web | `RD1.5-ride-monitoring-web-reports.md` | Sonnet | `/audit-phase RD1` |
| 6 | app | `rideapp/docs/prompts/RD2.1-scaffold-signin.md` | Sonnet | `/r-subphase RD2.1`, `/clear`, `/r-check RD2.1` |
| 7 | app | `RD2.2-rider-fare-hire-track.md` | Sonnet | same |
| 8 | app | `RD2.3-driver-onboarding.md` | Sonnet | same |
| 9 | app | `RD2.4-driver-online-offers-trips.md` | **Opus** | same |
| 10 | app | `RD2.5-safety-notifications-background.md` | Sonnet | same |
| 11 | app | `RD2.6-polish-release.md` | Sonnet | `/r-audit RD2` |

You can start the app (step 6) once RD1.2 is done: RD2.1 needs only sign-in. RD2.2 needs RD1.3.

## What you (the human) must arrange
1. **Firebase project** (for push): create one, add an Android app `bd.gov.dscc.ride` and an iOS app, and download `google-services.json` and `GoogleService-Info.plist` plus a **service-account JSON** for the server. Put them on your machine and the VM yourself; never paste them into a chat. Without Firebase, the app still works with a foreground service and SMS reminders.
2. **Map tiles for production:** DSCC's own tile server or a paid provider. Public OpenStreetMap tiles are fine for testing only.
3. **OSRM data:** `make osrm-prepare` downloads about 300 MB and needs about 4 GB of RAM once while building.
4. **Apple developer account** (for iOS builds and TestFlight) and a **Google Play** developer account.
5. **SMS:** the owner's consent codes use the existing bulk SMS. Check your SMS balance before field tests.
6. **Two Android phones** (one rider, one driver) for the field test; an iPhone for the iOS check.
