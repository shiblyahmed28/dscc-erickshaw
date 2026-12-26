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
| ADR-M15 | 2026-12-09 | App sessions end like the web portals' (30 minutes idle; at most 10 hours for officers, 2 for citizens); no `offline_access` | The server's security rules are not loosened for the app without the owner asking; the app asks to sign in again |
| ADR-M16 | 2026-12-09 | The existing disabled `officer-mobile` client is reused (new redirect); `citizen-mobile` is its twin on the same login flow | One flow for all clients keeps the authenticator code on every staff sign-in (ADR-W-033) |
| ADR-M17 | 2026-12-09 | The Keycloak dev server pins its address (`KC_HOSTNAME`), so a Wi-Fi test sets `KEYCLOAK_PUBLIC_URL` in `.env`; `KEYCLOAK_EXTRA_ISSUERS` exists for a second address | No change to how the portals work |
| ADR-M18 | 2026-12-09 | The super admin is refused in the citizen app, unlike the citizen portal | The app has no "act as a citizen" picker; mixing the roles there would only confuse |
| ADR-M19 | 2026-12-09 | No `/login` screen: the role screen opens Keycloak's page with the role's client | One step fewer; Keycloak's page is the form |
| ADR-M20 | 2026-12-09 | A saved session is used only while the server settings point at the same sign-in server; changing the server signs out; Android backup is off | Tokens of one server mean nothing at another, and must not travel to a new phone |
| ADR-M21 | 2026-12-09 | Without network at start-up the saved session is kept and a retry is offered; only the sign-in server's refusal ends it | An officer in a dead spot should not have to type the password again |
| ADR-M22 | 2026-12-09 | The scan endpoint and the `can_scan` flag use `profile.view_via_qr`, the web resolver's permission, not `scan.perform` | One rule for web and app; the prompt asks for the resolver's permission |
| ADR-M23 | 2026-12-09 | The scan header is bilingual (`title_bn/en`, `subtitle_bn/en`) and never holds more than the officer may open on the web: outside their view a plate shows its number only | Root rules 3 and 9; police still need the plate to file a case |
| ADR-M24 | 2026-12-09 | A plate writes `ops_field_scan`; an owner card or licence writes only `ops_qr_resolution` | A card is not a vehicle seen on the road, and would count as an unknown QR |
| ADR-M25 | 2026-12-09 | `geolocator` is added now for "open app settings" (and for the case location in M2.1); recent scans are kept per officer and wiped on sign-out | An allowed package; names must not stay on a handed-over phone |
| ADR-M26 | 2026-12-09 | Profile values are sent ready to show in both languages (`value_bn`, `value_en`; dates `dd-mm-yyyy`, Bangla digits in `value_bn`) | The app draws any section without knowing its meaning |
| ADR-M27 | 2026-12-09 | Photos come through `/mobile/files/<id>/` as bytes, decided by `core.files.can_access`, pictures only, never cached on disk | The phone need not reach the file store, and gets no shareable link |
| ADR-M28 | 2026-12-09 | M1.2 and M1.3 are committed together | Their app code shares files; one full run covers both |
| ADR-M29 | 2026-12-09 | The app names the profile it files from; the server derives the case subject (a person is filed as driver when they have a driver record, else as owner) | The app holds no case rules |
| ADR-M30 | 2026-12-09 | The officer chooses the police division when more than one is allowed | The web's filing service requires it; the brief did not mention it |
| ADR-M31 | 2026-12-09 | Several offences make several cases (the web's rule); the answer lists them all, with `case_id`/`case_number` of the first | Matches X4.1 |
| ADR-M32 | 2026-12-09 | All active offences are offered, without a `subject_type` filter | Offences carry no subject type in the Police master |
| ADR-M33 | 2026-12-25 | The app sends a search as typed; the server reads Bangla digits and says what the text looks like (`kind`) | A plate is stored in both digit forms, and the app holds no number rules |
| ADR-M34 | 2026-12-25 | The last five searches stay on the phone per officer until sign-out; one the server calls an NID is never kept | The mockup shows recent searches; an NID must not stay on a phone |
| ADR-M35 | 2026-12-25 | More holds tasks, server, language, about and sign-out directly; the separate settings page stays for citizens and signed-out users | Fewer taps for an officer; the mockup has no picture of this tab |
| ADR-M36 | 2026-12-25 | One `GET /citizen/home/` answers the whole home screen; the server merges next steps and bills | Six calls on a slow phone network, and merging them would put status rules in the app |
| ADR-M37 | 2026-12-25 | The code length, resend time and password rule are read with `GET /public/citizen/code/` | They are settings of the server; the POST answer stays as neutral as it was |
| ADR-M38 | 2026-12-25 | Profile holds the citizen's data, language, server and sign-out directly, like More (ADR-M35); the test of the old settings page moved with it | One way of working for both roles |
| ADR-M39 | 2026-12-25 | The code is checked only with the last step; a wrong one goes back to the code step | The server has no separate check, and one would give attackers a free guess |
| ADR-M40 | 2026-12-25 | After sign-up the normal sign-in opens without the mobile number filled in | A mobile number must not travel in a URL (AGENTS) |
| ADR-M41 | 2026-12-25 | The portal's address is the API address without `/api/v1`, plus `/citizen`; a message link is rebuilt from its path | Only our own portal can open, whatever a message says, and no second setting is needed |
| ADR-M42 | 2026-12-25 | The profile is read-only; completing or changing it opens the portal's page | The portal's form has NID, address and photo rules; a native form is a gap in `TODO.md` |
| ADR-M43 | 2026-12-26 | Three `GET /citizen/my-applications/…` answers carry the words and what the citizen may do now; the actions are the web's own addresses | The web page puts these together from five calls and its own texts; doing that in the app would copy status rules into Dart |
| ADR-M44 | 2026-12-26 | The app asks for an inspection time only after "yes", and offers none while the garage's ward has no police division | A booking binds the citizen to a visit; the server would refuse the request anyway |
| ADR-M45 | 2026-12-26 | Documents, invoices and receipts are downloaded with the sign-in into the phone's cache, which is emptied before each download, and opened with the phone's viewer (`open_filex`); a picked file is held in memory only | The phone need not reach the file store (as ADR-M27), and no pile of personal papers stays on it; the brief said the documents folder |
| ADR-M46 | 2026-12-26 | Licence applications are in the list, and open in the portal until M4.2 | Their pages have exams and permits that M4.2 builds |
| ADR-M47 | 2026-12-26 | After paying, the provider's page ends on `/public/app/paid/` ("go back to the app"); the app asks the server how the payment stands every 4 seconds and when it comes back to the front | The portal's return page needs a sign-in in the browser. A deep link needs a second Android start mode beside the sign-in library, and nothing depends on it |
| ADR-M48 | 2026-12-26 | One key for each attempt, kept only while no answer came | A lost answer cannot make a second payment; a refused try is a new attempt |
| ADR-M49 | 2026-12-26 | No share button of our own; the PDF viewer has one. The bank deposit slip opens the portal's form | No share package is on the allowed list; the slip form is a rare path |
| ADR-M50 | 2026-12-26 | One new read answers what a registration draft holds and still needs; each step is saved with the web form's own calls | The app needs no rule of its own, and the web and the phone keep one draft |
| ADR-M51 | 2026-12-26 | The applicant's data comes from the profile; vehicle photos and the notes of a regularisation stay in the portal | One place to change personal data; the two rare parts are gaps in `TODO.md` |
| ADR-M52 | 2026-12-26 | The server describes the driving and garage forms field by field, and one screen draws both (`lib/features/citizen/apply/licence/` instead of the `driving/` and `garage/` folders of the prompt) | Which parts and fields are asked for depends on ticks and settings; two screens would copy those rules into Dart |
| ADR-M53 | 2026-12-26 | The premises' location is the phone's position, taken once at a tap; no map | No map package is on the allowed list, and the server finds the ward from the point |
| ADR-M54 | 2026-12-26 | No "not a … driving licence" line in the app, although the mockup and the prompts of M4.2 and M4.3 have one | The human's later decision for the whole system (root ADR-X90) |
| ADR-M55 | 2026-12-26 | A vehicle and a licence are one kind of card from one call; the QR is a PNG in the answer | One screen draws both, and the QR can be shown without internet |
| ADR-M56 | 2026-12-26 | The last answer is kept in the app's private preferences per person and removed at sign-out; offline there is only the card and its QR, no buttons | The prompt asks for a read-only view; a refusal of the server is never hidden behind the kept copy |
| ADR-M57 | 2026-12-26 | Without `android/key.properties` a release build is signed with the debug key and says so; the human makes the keystore and types its passwords (`README.md`, Signing) | The prompt asks for the fallback; an AI must not hold or type the release password |
| ADR-M58 | 2026-12-26 | The Wi-Fi APK is the `local` flavor with the laptop's address built in; `dist/` names hold the kind, version and date | One flavor may use plain HTTP, and the live one never |
| ADR-M59 | 2026-12-26 | The live check script only reads public addresses and never signs in; a clock more than 10 seconds off is a failure | It can be run by anyone at any time; an authenticator code lives for 30 seconds |
| ADR-M60 | 2026-12-26 | Plate and chip taps go to `/mobile/vehicles/<id>/tags/`, which uses the web's checks and answers with the steps, the level and the reason in words; the level counts the taps of the last 15 minutes | The app holds no rule about tags; `/tags/…` answers with codes for the web's own texts |
| ADR-M61 | 2026-12-26 | A chassis tap is recorded in the officer's own open inspection of that vehicle, if there is one; otherwise it is a roadside check, which alerts but freezes nothing | The app has no inspection screen, and X13.2 freezes a chassis only at an inspection (the prompt of M7.1 names no difference) |
| ADR-M62 | 2026-12-26 | The simulator is offered only by the `local` app **and** only when the server has it on; it needs the same right as a real tap | Hard rule 18; either half alone could be wrong |
| ADR-M63 | 2026-12-26 | One small piece of Kotlin opens the phone's NFC settings; `nfc_manager` reads the tag once, from what Android already read | No package on the list opens that page; every extra reading counts as a tap of the chip |
