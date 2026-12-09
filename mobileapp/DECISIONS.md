# Decisions (ADR-M)

| ID | Date | Decision | Why |
| --- | --- | --- | --- |
| ADR-M01 | 2026-12-07 | One app for citizens and officers; a role chooser picks the Keycloak client | One install, the same accounts as the web, simpler for DSCC |
| ADR-M02 | 2026-12-07 | Login through the Keycloak page in a browser tab (PKCE); no password field in the app | Same login rules and TOTP as the web; SSO into the portal pages |
| ADR-M03 | 2026-12-07 | Two clients, `citizen-mobile` and `officer-mobile`; the server refuses crossed use (`WRONG_APP_ROLE`) | Citizen and staff login flows differ |
| ADR-M04 | 2026-12-07 | Citizens use the existing `/citizen/` API; officers use a thin `/mobile/` API | No duplicate business logic |
| ADR-M05 | 2026-12-07 | Server-driven next steps, trackers, allowed actions and profiles | The app never decides status or rules |
| ADR-M06 | 2026-12-07 | Common citizen jobs are native; rare services, manufacturer and model approval open in the in-app browser tab | "Everything the web can do" without building every form twice |
| ADR-M07 | 2026-12-07 | Flavors `local` (HTTP allowed) and `live` (HTTPS only) | Safe live build; easy laptop testing |
| ADR-M08 | 2026-12-07 | Riverpod without code generation; hand-written `fromJson` | Fewer moving parts |
| ADR-M09 | 2026-12-07 | No masking for officers; citizens see only their own records | DSCC policy (ADR-X01) |
| ADR-M10 | 2026-12-07 | Android first; iOS later | Most users have Android phones |
| ADR-M11 | 2026-12-09 | Material widgets come from the `material_ui` package, which `flutter create` adds (not on the AGENTS §5 list); the unused `cupertino_icons` is removed | Flutter 3.50 deprecates `package:flutter/material.dart`, and `flutter analyze` must report no issues |
| ADR-M12 | 2026-12-09 | Android `namespace` is `bd.gov.dscc.erickshaw`, the same as the application id; the login redirect scheme is set now | One name everywhere; `flutter_appauth` does not build without the redirect placeholder (the redirect itself is M1.1) |
| ADR-M13 | 2026-12-09 | The `live` flavor starts on `https://spectrumbd.net/erickshaw/`, offers only that preset and refuses `http://` addresses; both flavors share the application id | Real users never see laptop settings; one login redirect scheme serves both |
| ADR-M14 | 2026-12-09 | The generated `app_localizations*.dart` files are not committed (`flutter pub get` writes them) | Generated files are never edited by hand and would only add noise |
