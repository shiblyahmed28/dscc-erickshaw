# About the app

## Why

Most e-rickshaw owners and drivers use a smartphone but rarely a computer. With the app they can apply, pay and follow their application from the phone, and see "what to do next" in plain Bangla. Officers on the road can identify any e-rickshaw, owner or driver in seconds by scanning a QR code, and can file a case on the spot.

## How it works

The app keeps no business data of its own. Every screen calls the web server's API; the same server serves the citizen and officer portals. A change made in the app shows on the web immediately, and the reverse.

Login uses Keycloak through the phone's browser tab:
- **`citizen-mobile`** client for citizens: the same login as the citizen portal.
- **`officer-mobile`** client for officers: password plus the authenticator code, the same as the officer portal.

## Native screens and web pages

The common jobs have native screens; the less common ones open the web portal inside the app.

| Native screens | In-app browser (web portal, already signed in) |
| --- | --- |
| Sign-up, home with next steps, applications and tracker, answering returns, booking, payments and fines, documents and QR | Transfer of ownership, duplicate plate and other services after registration |
| E-rickshaw registration, driving licence, garage and charging licence applications | Manufacturer licence and model approval |
| Officer scan, profiles, file case, search, my cases, tasks list | Processing and approving applications (officer portal) |

## Not in this version

- iPhone build
- Play Store release
- Push notifications
- Full offline mode (only a read-only cache of "my vehicles and licences")
- Chatbot
