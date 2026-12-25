# DEMO.md: a 10-minute demo of the mobile app

One citizen and one police officer, on two phones (or one phone and the emulator), against the laptop. All people and numbers are invented; payments are the mock gateway.

## Before the demo (about 10 minutes)

1. `make up` and, once per database, `make demo-seed`.
2. `make mobile-apk-local`, then install the file it names on both devices: `adb -s <device> install -r mobileapp/dist/<file>.apk`.
3. `make mobile-reverse` (again after a cable was unplugged). In the app: Settings → Server → USB → Test connection: **OK**.
4. Citizen phone: sign in as a demo citizen with a registered e-rickshaw. Officer phone: sign in as a police case officer, who needs the authenticator app.
5. Have the QR of that e-rickshaw ready: officer web portal → the vehicle → card or plate PDF, on the laptop screen or printed.
6. Have a free chassis number and its sale code ready (`backups/demo-sheet.md`).

## The demo

| Minute | Who | Do | Show |
| --- | --- | --- | --- |
| 0–1 | Citizen | Open the app | The home page: "আপনার করণীয়" says what waits, in Bangla; switch to English and back |
| 1–4 | Citizen | Services → register an e-rickshaw; chassis and sale code; a garage; photos of the papers; check and send | Only licensed garages with free places are offered; the draft stays if the app is closed |
| 4–5 | Citizen | Pay the form fee with the test gateway | The receipt opens as a PDF; the step tracker moves on |
| 5–7 | Officer | Scan the QR of the registered e-rickshaw | Owner, driver, fitness and warnings on one page |
| 7–8 | Officer | File a case: one offence, one photo, send | The amount comes from the server; the case number appears |
| 8–9 | Citizen | Payments → fines → pay | The fine arrived by itself; after paying it is settled |
| 9–10 | Officer | My cases → the same case | It shows as paid |

## If something goes wrong

| What you see | Do |
| --- | --- |
| "Cannot reach the server" | `make mobile-reverse`, then Test connection |
| The one-time code is refused | Set the phone's clock to automatic time, use the next code |
| No SMS arrives | On the laptop the messages are in the officer portal's test outbox (mock SMS) and e-mails in Mailpit |
| The QR is not read | Type the code from the QR's address with "টোকেন লিখুন" |

After the demo nothing needs cleaning: the data is invented. To start again with fresh data, ask before anything is deleted.
