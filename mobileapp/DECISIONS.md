# Decisions (ADR-M)

| ID | Date | Decision | Why |
| --- | --- | --- | --- |
| ADR-M01 | 2026-12-01 | The app is a simple demonstration app. There is no offline queue, biometric lock, pinning or push. | Keep scope small for the demo and for building with free models |
| ADR-M02 | 2026-12-01 | Login goes through the Keycloak page in the phone's browser (client `officer-mobile`, PKCE). There is no password field in the app. | The same account and TOTP as the web, with no new login rules |
| ADR-M03 | 2026-12-01 | A thin backend `/api/v1/mobile/` API with server-driven profile sections | One simple contract. The app has no type-specific profile code, and Bangla labels come from the server |
| ADR-M04 | 2026-12-01 | Plain HTTP is allowed in the app (Android cleartext, iOS ATS off) | Demo on a local network only. Must be removed before any real use |
| ADR-M05 | 2026-12-01 | `KEYCLOAK_EXTRA_ISSUERS` (dev only) accepts the laptop-IP issuer | Wi-Fi demos. USB with `adb reverse` needs no change |
| ADR-M06 | 2026-12-01 | Riverpod without code generation; hand-written `fromJson` | Fewer tools and fewer failure points for the AI builder |
| ADR-M07 | 2026-12-01 | The release APK is signed with the debug key | Demo install only; no store release |
| ADR-M09 | 2026-12-07 | One app, two server presets (local and live); HTTP allowed only for local issuers; live uses HTTPS with normal certificate checks | Develop on the laptop, demo on the VM without a second app |
| ADR-M08 | 2026-12-01 | No masking. Officers see full NID and mobile numbers | DSCC policy (Revision X ADR-X01) |
