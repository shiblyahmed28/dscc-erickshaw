# UI guide

**Reference: `docs/mockups/mobile-app-mockup.html`** (16 screens). Open it in a browser while building.

## Principles

1. **One main job per screen**, with a big button at the bottom.
2. **Long forms are split into short steps**, with progress dashes at the top.
3. **"আপনার করণীয়" and "এরপর কী?"** always tell the citizen what to do next, using the server's text.
4. **Icons and colour next to every main action**, so people who read little still recognise it.
5. **Errors in plain Bangla** with what to do: "আবার চেষ্টা করুন", "অফিসে যোগাযোগ করুন".

## Tokens

| Name | Hex | Use |
| --- | --- | --- |
| green | `#0F5C46` | main colour, DSCC |
| green-ink | `#0A4535` | status bar, headings |
| green-soft | `#E6F0EA` | selected and success backgrounds |
| gold | `#D99A1C` | "আপনার করণীয়", the scan button, the current step |
| gold-soft | `#FBF1DC` | todo cards |
| red | `#B3322A` | alerts, file case, fines |
| blue | `#1F5A9E` | Police, driving licence |
| brown | `#8A5418` | manufacturer |
| plum | `#6A3F8F` | garage and charging |
| paper | `#F7F8F6` | screen background |
| ink | `#1C2420` | body text |
| ink-2 | `#56625C` | muted text |

**Server `colour` values:**

| Value | Mapped to |
| --- | --- |
| green | green |
| amber | gold |
| red | red |
| grey | `#607D8B` |
| blue | blue |

## Type and sizes

- **Font:** Noto Sans Bengali; Noto Serif Bengali 700 for big screen titles.
- **Sizes:** body 15–16; captions at least 12; screen titles 19–20.
- **Buttons:** at least 46 px high, radius 12. Cards radius 14. Screen padding 12–16.
- **Touch:** every target at least 48×48.

## Components (in `lib/core/widgets/`)

| Widget | Purpose |
| --- | --- |
| `TodoCard` | gold box with a list of next actions and buttons |
| `StepTracker` | vertical steps: done (green tick), current (gold ring), pending (grey); date and who is waited for |
| `ProgressDashes` | wizard and application progress |
| `StatusChip` | small coloured pill |
| `AlertBanner` | danger or warning with an icon |
| `InfoCard` | title plus label/value rows; links in green with a chevron |
| `PlateCard` | registration number in a bordered box |
| `LicenceCard` | blue card with photo, name, number and validity; for driving licences, "এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়" |
| `DocumentPicker` | dashed box, turns into a green tick when a document is added |
| `ConfirmSheet` | bottom sheet showing payer and total before an action that costs money |

## Navigation

- **Citizen bottom bar:** হোম · আবেদন · পেমেন্ট · গাড়ি · প্রোফাইল.
- **Officer bottom bar:** হোম · খুঁজুন · (gold round scan button) · মামলা · আরও.
- **Officer header colour by organisation:** DSCC green, Police blue.

## Language

- Bangla is the default. In Bangla mode, numbers the app formats use Bangla digits.
- Money: `৳ ১,১৫০` / `Tk 1,150`. Dates: `৪ ডিসেম্বর ২০২৬`.

## Small screens

Every screen must work at 360×640 with the large system font, with no overflow. Widget tests check this.
