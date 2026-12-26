# LIVE_TEST.md: the app against the live server

Run by the human with two phones **on mobile data** (Wi-Fi off): one citizen, one officer. Payments there are the mock gateway. Use accounts made for the test, never another person's data. Write ✅ or what happened in the last column.

## Before

1. `bash mobileapp/tool/live_check.sh` ends with "All checks passed". Each failed line says what to do on the server ([`README.md`](README.md), Live server).
2. `make mobile-apk-live`; install the file it names on both phones.
3. In the app: Settings → Server shows "লাইভ (spectrumbd.net)"; Test connection: **OK**.

## The test

| # | Who | Do | Expected | Result |
| --- | --- | --- | --- | --- |
| 1 | Officer | Sign in with the password and the authenticator code | The officer home with today's numbers | |
| 2 | Officer | Scan the QR of a card or plate printed from the live system | The vehicle's profile opens | |
| 3 | Officer | Compare it with the same vehicle in the officer portal | The same owner, driver, dates and warnings | |
| 4 | Officer | File a case with one photo | A case number; the case is in the officer portal and in the owner's app | |
| 5 | Citizen | Sign up with a new mobile number (or e-mail) and its code | The citizen home (by SMS only when the server has an SMS sender) | |
| 6 | Citizen | Register an e-rickshaw with a free chassis and its sale code; pay; send | It is in the officer portal's list of applications | |
| 7 | Officer (web) | Return the application with a reason | The app shows the return in "আপনার করণীয়" | |
| 8 | Citizen | Answer it with a new photo | The next step changes; the officer sees the photo on the web | |
| 9 | Citizen | Pay a due fee | The payment is in the portal as paid; the receipt opens as a PDF | |
| 10 | Citizen | Vehicles and licences: open a licence or card PDF | It opens | |
| 11 | Both | Officer scans the QR on the citizen's screen | The profile opens | |
| 12 | Officer | Search by plate in Bangla digits, by NID and by mobile | The right records | |
| 13 | Citizen | Open one of the other services | The citizen portal opens, signed in | |
| 14 | Both | Sign out, then sign in again | The password is asked for | |

## After

Give Claude Code the lines that failed, with a screenshot (nothing secret in it) and the time.
