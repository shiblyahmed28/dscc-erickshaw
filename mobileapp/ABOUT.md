# About the DSCC Officer app

## Purpose

This app is for the demonstration to DSCC, Dhaka Metropolitan Police and BUET. It shows that an officer on the road can identify any registered e-rickshaw, its owner and its driver in seconds. If the officer has permission, they can also file a case and fine on the spot. The owner or driver then pays from the citizen portal.

## Who uses it

| User | Can do |
| --- | --- |
| Police case officer, traffic inspector | log in, scan, see profiles, search, file cases and fines, see their cases |
| DSCC officer (CRO, inspector, verification) | log in, scan, see profiles, search; file cases only if their role has the case permission |
| Citizen, manufacturer | cannot use the app (a friendly screen sends them to the web portal) |

The server decides what each officer may do, using the roles and permissions from the officer web portal.

## Features (Phase M)

1. Login with the same account as the web (password plus authenticator code).
2. Scan the QR on a plate, card or driving licence, or type the token by hand.
3. Profile with warnings first: suspended, fitness expired, unpaid dues, unpaid fines. Then the details: owner, driver ("চালক নেই" if none), garage, fitness and cases.
4. File a case: offences, place, note, up to 3 photos, who pays and how much, case number.
5. My cases and case details, with payment status.
6. Search by registration number, NID, mobile or licence number.
7. Home with today's numbers, recent scans and cases; settings for language, theme and server.

## Live server

The app is built and tested on the laptop first (M0–M4). M5.1 points it at the live system at `https://spectrumbd.net/erickshaw/` (VM 36.255.69.12), so officers scan real QR codes and see the data stored on the VM.

## Not in the demo app

These items are left out on purpose:
- offline mode
- push notifications
- biometric lock
- accident reports
- maps
- the citizen app (a separate project later; this app is for officers only)
- Play Store release
- the AI chatbot

They can come later.

## Technology

The app uses Flutter with Riverpod, go_router and dio. Login is handled by Keycloak through the phone's browser (`flutter_appauth`, PKCE). QR scanning uses `mobile_scanner`.

The backend is a small `mobile` API inside the existing Django system. It reuses the existing QR, profile, enforcement and search services.

## Configurable values

The app has no hard-coded fees, fines or rules. Fine amounts, payers, statuses, labels and permissions all come from the server. On the phone, only these can be changed:
- server addresses
- language
- theme
