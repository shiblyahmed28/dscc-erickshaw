# UI guide — friendly and clear

The app is used by officers standing on the road, often in sunlight, with one hand. Big touch targets, few words, strong colours for status.

## Colours (`lib/core/theme/app_colors.dart`)

| Name | Hex | Use |
| --- | --- | --- |
| primary | `#0B6E4F` | DSCC green: app bar, main buttons |
| primaryDark | `#08513A` | pressed, dark theme accents |
| accent | `#F2A900` | highlights, scan frame |
| police | `#1F4E9A` | police organisation badge |
| success | `#2E7D32` | status green (active, paid) |
| warning | `#ED6C02` | status amber (due soon, pending) |
| danger | `#C62828` | status red (suspended, expired, unpaid fine) |
| grey | `#607D8B` | status grey (closed, unknown) |
| surface | `#F7F9F8` (light) / `#121614` (dark) | backgrounds |

Server `colour` values map: green → success, amber → warning, red → danger, grey → grey, blue → police.

## Type and spacing

- Font: Noto Sans Bengali for both scripts. Sizes are titleLarge 22, titleMedium 18, body 16 and label 14. Nothing smaller than 13.
- Spacing steps are 4, 8, 12, 16, 24 and 32. Screen padding is 16.
- Card corner radius 16; button height at least 52; touch targets at least 48×48.

## Components

- **PrimaryButton:** full width, rounded, with an icon on the left and Bangla text.
- **StatusChip:** a coloured pill with white text, shown in the profile header and list tiles.
- **Alert banner:** a full-width coloured strip with an icon and text. Several banners stack, the most serious first.
- **InfoCard:** a section title, then label/value rows. Labels are grey and 14; values are black and 16; values that link somewhere are green with a chevron. Long values wrap and are never cut off.
- **EmptyState / ErrorState:** an icon, one sentence and an "আবার চেষ্টা করুন" button.
- **LoadingView:** a centred spinner with a short text ("লোড হচ্ছে…"). A sheet over the camera is used for scans.

## Screens

- **Login:** green top half with a white app mark and "DSCC অফিসার". White bottom card with one big "লগইন করুন" button, a small "সার্ভার সেটিংস" link, and the version at the bottom.
- **Home:**
  - Officer card: initials circle, name, designation and an organisation badge (green for DSCC, blue for Police).
  - A very large "QR স্ক্যান করুন" button with a QR icon.
  - Three stat tiles: scans today, cases today and fines today in ৳.
  - Recent scans, then recent cases.
- **Scan:** full-screen camera with a dark overlay outside a rounded square frame in the accent colour. A torch button at the top right, a "টোকেন লিখুন" button at the bottom, and a hint text ("QR কোডটি ফ্রেমের মধ্যে ধরুন").
- **Profile:**
  - Header card: photo (or icon), title (the registration number, large), subtitle and a big status chip.
  - Alerts under the header, then the section cards.
  - A sticky bottom button "মামলা দিন" in danger red, only when it is allowed.
- **File case:** a step feeling on one scrollable page: offences (checkbox tiles with the amount in ৳ on the right), place, note, photo thumbnails, then a sticky "পরবর্তী" button. A bottom sheet for confirmation shows the payer and total in large type.
- **Success:** a big green tick, the case number in large text with a copy button, and two buttons.
- **Search:** a large rounded field with a search icon, a kind hint, then recent searches or results.

## Language

- Write short and polite. Use Bangla digits in Bangla mode for numbers the app formats (counts, money). Show server values as they arrive.
- Money: `৳ ১,৫০০` in Bangla and `Tk 1,500` in English, using `intl` `NumberFormat`.
- Dates: `১ ডিসেম্বর ২০২৬, বিকাল ৩:২০` in Bangla mode.

## Check on small phones

Every screen must work on a 360×640 screen with system font size large, with no overflow stripes. Widget tests check this.
