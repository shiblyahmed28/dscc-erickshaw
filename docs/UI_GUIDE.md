# UI_GUIDE.md — look, language, pages

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

> **Revision W (2026-11-25):** header box (name, role, designation/rank, zone or division, organisation), police branding beside the DSCC branding, a step tracker with the next action for citizens, and bn/en strings for every new item (W1.3, W5.1). Bangla input only by default (setting `INPUT_LANGUAGE`).

The approved reference is the dashboard mockup (`docs/design/dscc-dashboard.html`). Match its layout, tokens and behaviour.

## 1. Themes

Three themes, switched from the **footer** (segmented control), saved to `iam_user.preferred_theme` (and `localStorage` before login). Implemented as CSS variables on `<html data-skin="dscc|light|dark">` in `src/shared/theme/tokens.css`. Components use only variables.

| Token | DSCC (default) | Light | Dark |
| --- | --- | --- | --- |
| `--bg` | `#eef3f0` | `#f6f7f8` | `#0e1412` |
| `--surface` | `#ffffff` | `#ffffff` | `#16201c` |
| `--ink` | `#10231b` | `#16191c` | `#e5eee9` |
| `--muted` | `#5a6b63` | `#636b73` | `#9aaca3` |
| `--brand` | `#006a4e` | `#0b7a55` | `#34b082` |
| `--side` (sidebar) | `#00553e` | `#ffffff` | `#0a100e` |
| `--side-ink` | `#e3f2ea` | `#2c3338` | `#c9d8d0` |
| `--top` (header) | `#006a4e` | `#ffffff` | `#121b18` |
| `--accent` (alerts) | `#d62839` | `#c62334` | `#ff5a6a` |
| `--line` | `#dbe4df` | `#e3e6ea` | `#25332d` |
| `--soft` | `#e4efe9` | `#f0f4f2` | `#1b2823` |

Status colours (all themes): good `#1a8f5a`, warning `#c98a00`, critical = `--accent`.
**Zone colours are data** (`geo_op_zone.colour_hex`), identical in every theme, used for plates, map polygons, zone chips and zone series in charts. Never reuse a status colour as a zone colour.

The DSCC theme uses the national-portal green with a red accent. Replace the placeholder emblem with DSCC's official logo only when DSCC supplies it for this project.

### Tailwind class names for the tokens (P0.3, `src/shared/theme/tokens.css`)

| Token | Utility classes |
| --- | --- |
| `--bg` | `bg-canvas` |
| `--surface` | `bg-surface` |
| `--ink` | `text-ink` |
| `--muted` | `text-muted` (muted **text**; shadcn's `bg-muted` is rewritten to `bg-soft` in `ui/`) |
| `--brand`, `--brand2` | `bg-brand` `text-brand` `border-brand` · `bg-brand2` |
| `--side`, `--side-ink`, `--side-active` | `bg-side` · `text-side-ink` · `bg-side-active` |
| `--top`, `--top-ink` | `bg-top` · `text-top-ink` |
| `--accent` | `text-accent` `bg-accent` (alert red; focus ring uses it). shadcn's hover "accent" is `bg-soft` in `ui/` |
| `--line` | `border-line` |
| `--soft` | `bg-soft` |
| `--good`, `--warn`, `--bad` | `text-good` `bg-good/15` · `text-warn` · `text-bad` |

Switch skins by setting `<html data-skin="dscc|light|dark">` (`ThemeProvider`, key `dscc.skin`); language key is `dscc.lang`. Never hard-code a colour; zone colours are passed as props from the API.

## 1a. UI styles (Revision X, X12.1)

Three **styles** sit above the skins: `classic` (everything described in §1, unchanged), **নগর নথি** `nothi` (paper and ink, sindoor red, ruled registers) and **পথ** `poth` (charcoal and signal yellow). `<html data-ui="classic|nothi|poth">` selects one; `data-skin` (dscc, light, dark) belongs to classic only: under the other two it is ignored in CSS, the skin switch is hidden and `dark:` utilities do not apply. Mockups: `docs/mockups/poth-ui-mockup.html`, `docs/mockups/system-ui-mockup.html`.

**Which style is shown** (`src/shared/style/styles.ts`, `resolveStyle`, tested as a table):

1. `?ui=<style>` in the address: this browser tab only (`sessionStorage`), for demonstrations; any known style, even one not on offer.
2. The user's own choice, when the administrator lets users choose (`UI_STYLE_USER_SWITCH`) and the style is still in `UI_STYLES_ENABLED`. It is saved on the account (`iam_user.ui_style`, `GET/PATCH /iam/me/preferences/`), so it follows the user to another browser; `localStorage` keeps a copy for the first paint.
3. `UI_STYLE_DEFAULT` (starts `classic`), from the public `GET /core/appearance/`.

**The frames (X12.3).** Under `nothi` and `poth` the officer and citizen portals have their own frame (`shared/layout/PothOfficerLayout.tsx`, `NothiOfficerLayout.tsx`, `CitizenShell.tsx`); classic keeps its sidebar. Poth: charcoal bar with the modules as tabs, command search, bell, language and avatar; a white sub-header with crumb, title and the module's pages as underline tabs; below 820 px a ☰ drawer. Nothi: dark ink rail of text (module headings, marigold bar on the current page), a paper bar with the Bangla and English date; drawer below 900 px. Citizen poth: pill navigation and a bottom tab bar of five on a phone; citizen nothi: a ruled line of text links. **The menu is one list** (`useOfficerGroups`): never build a second one for a style. The Bangla date is `formatBanglaCalendar` (`shared/i18n/banglaCalendar.ts`, revised Bangladesh calendar). `data-slot` hooks for the CSS: `count`, `nav-heading`, `nav-item`, `module-tab`, `page-tab`, `pill`, `tab`; `data-shell` names each frame.

**Nothi officer screens (X12.4).** Per-style JSX only where the prompt allows: `DashboardPage` (kicker, greeting, lede, `Ledger`, `MyDesk`, `ZoneBars`, `InkBars`), the file view (`features/nothi/FileView.tsx`: `FileHead` with the round step stamp, `FileFolder` tabs that are left out when empty, `NoteSheet`, `DecisionBox` around the existing `DecisionPanel`) on the officer review and the application page, and `FilterSentence` on the vehicle, owner/driver and licence registers. Data hooks and actions are the classic ones; two views of the same numbers share one function (`dashboard/lib/kpiItems.ts`). CSS hooks: `data-slot` `ledger`, `my-desk`, `zone-bars`, `ink-bars`, `file-head`, `file-stamp`, `file-folder`, `note-sheet`, `decision-box`, `filter-sentence`, `plate`. Charts take `--chart-main` (ink in nothi).

**The editor (X12.2).** *Master settings → Appearance* (`/settings/appearance`, `appearance.manage`; publishing needs `appearance.publish`) changes the colours, three fonts, corner radius and text size of each style. What it publishes is served as `/api/v1/public/appearance.css` and linked after the inline script in each `index.html`; the selectors (`html:root[data-ui='poth']`) are more specific than `tokens.css`, so they win whatever the load order. `tokens.css` holds the built-in look and is still what a page shows when nothing is published (`make check-theme` keeps the server's copy equal). Only a colour, a whole number and a font from the fixed list can be sent; the server refuses everything else and refuses to publish a pair of colours below its contrast minimum (4.5:1 for text and buttons, 3:1 for status colours on a card). `--font-size-base` is the body text size. A new font = a package, a loader in `src/shared/style/fonts/`, an entry in `core/theme_tokens.FONTS`.

The inline script in each `index.html` sets `data-ui` before the first paint from `?ui=` or `localStorage['dscc.ui']`. `UiStyleProvider` (in `AppProviders`) keeps it right afterwards and loads the style's fonts; `useUiStyle()` gives `style`, `appearance`, `choice`. Without a provider (a component on its own) everything is classic.

**The token contract.** Every style sets the same variables, which components already use through the Tailwind names (`bg-surface`, `text-ink`, `bg-side`, …): `--bg --surface --ink --muted --brand --brand2 --side --side-ink --side-active --top --top-ink --line --soft --accent --good --warn --bad --radius --font-sans`, and from X12.1 also `--font-head`, `--font-num`, `--signal`, `--signal-ink` (poth's "now / this" highlight; the `signal` button variant), `--primary-ink`, `--line-strong`, `--tab-mark` and `--z1…--z5` (zone colours as a fallback only; zones stay data). Classic's values are today's. The palettes are in `src/shared/theme/tokens.css` (`html[data-ui='nothi']`, `html[data-ui='poth']`, after the skins). The waiting colour is darker than in the mockups (`#8f5a00` poth, `#8a5a05` nothi) so small text reaches AA contrast. **No component hard-codes a colour** (`src/shared/style/style.test.ts` fails on a hex or `rgb()` outside the map, chart and print files that already had one).

| Style | Headings | Text | Numbers and IDs |
| --- | --- | --- | --- |
| classic | Hind Siliguri | Hind Siliguri | Hind Siliguri |
| nothi | Tiro Bangla | Anek Bangla | IBM Plex Mono |
| poth | Anek Bangla, `font-stretch: 112%`, weight 650 | Noto Sans Bengali | Archivo, tabular |

Fonts are self-hosted (`@fontsource` packages) and loaded by a dynamic import only when the style is shown (`src/shared/style/fonts/`); a classic user downloads none of them (checked in `e2e/ui-style.spec.ts`).

**Base elements by CSS only** (`src/shared/style/ui-styles.css`, unlayered so it wins over utilities; nothing in it matches classic). Components carry `data-slot` / `data-variant` attributes for it: `ui/button` (poth: charcoal primary, white bordered secondary, yellow `signal`; nothi: sindoor primary, ink-bordered secondary), `ui/input`, `ui/tabs` (underline), `ui/dialog` and `ui/sheet`, `StatusChip` (poth: soft pill with a dot; nothi: a stamp; **the same text and tone in every style**), `PageHeader` (optional `kicker`, heading font), `DataTable` header and density, `EmptyState`, `ErrorState`. Focus: poth 2 px ink outline plus a yellow halo; nothi 2 px sindoor outline.

**The switch** ("Look: Classic · City File · Path", `UiStyleSwitch`, each with a small picture): officers open it from the palette button beside their name in the header (`StyleButton`); citizens find it in the footer and on the profile page (`CitizenStyleSwitch`, only when signed in). It is not shown when users may not choose or only one style is on offer.

**Print, tests and pictures (X12.7).** City File and Path print through one `@media print` block at the end of `ui-styles.css` (black on white, no working chrome, panels flow as blocks, rows are not split, table heads repeat); classic keeps its own rules. The same four screens in the three looks (`docs/images/ui-styles/<style>-<dashboard|register|file|citizen>.webp`; retake with `docker compose --profile e2e run --rm -e E2E_STYLE=classic -e E2E_SHOTS=1 e2e e2e/style/screens.spec.ts`, then copy from `frontend/e2e/.shots/`):

| Screen | Classic | City File | Path |
| --- | --- | --- | --- |
| Dashboard | ![](images/ui-styles/classic-dashboard.webp) | ![](images/ui-styles/nothi-dashboard.webp) | ![](images/ui-styles/poth-dashboard.webp) |
| Register | ![](images/ui-styles/classic-register.webp) | ![](images/ui-styles/nothi-register.webp) | ![](images/ui-styles/poth-register.webp) |
| A file | ![](images/ui-styles/classic-file.webp) | ![](images/ui-styles/nothi-file.webp) | ![](images/ui-styles/poth-file.webp) |
| Citizen home (phone) | ![](images/ui-styles/classic-citizen.webp) | ![](images/ui-styles/nothi-citizen.webp) | ![](images/ui-styles/poth-citizen.webp) |

Writing a spec that works in every look: find things by role and label that all looks share (`getByRole('navigation').first()`, `APPROVE_BUTTON`, `openFolderTab`, `officerMenu` in `e2e/helpers.ts`); `FULL_STYLE` says which look a full run is in. `make e2e-style STYLE=… FULL=1` runs the whole suite in one look (ADR-X110).

**Citizen and homepage (X12.6).** The citizen home branches on the style (`features/poth/CitizenHome.tsx`, `features/nothi/CitizenHome.tsx`; one data hook `useCitizenHome`); `Journey` draws the tracker's stages as a vertical line (poth) or a ruled route (nothi) and keeps the tracker's hooks; `NextStepBox` has `tone` `now` or `ticket`. Other citizen pages use tokens and CSS only (`data-portal="citizen"`, 44 px targets). The homepage (`homepage/js/ui.js`, `css/poth.css`, `css/nothi.css`) picks its style from `?ui=`, the appearance API or `HOME_UI`, then links `appearance.css`; classic is `site.css` alone. **Poth officer screens (X12.5).** `features/poth/`: `PothDashboard` (StatRow, `TransitLine`, `MyTasks`, `ZoneLines`), `PothInbox` + `TaskPane` (split view; `?selected=` in the URL; keys J K A R from `shortcuts.ts`; the bar is `data-slot="action-bar"` and its buttons `data-action`), `FacetShell` (facet column, chips, phone sheet) with `useFacetCounts` (one `page_size=1` request per choice, the other filters kept) and `useHiddenColumns`. Facets write the page's own filter state; never give a facet a query of its own. **Layouts** (X12.3): classic keeps its sidebar and bars; nothi and poth have their own officer and citizen frames (`shared/layout/NothiOfficerLayout.tsx`, `PothOfficerLayout.tsx`, `CitizenShell.tsx`) built from one menu (`officerShell.ts`). Under nothi and poth the in-page citizen tabs are not shown beside the style's own navigation (poth: none; nothi: phones only). Print: nothi and poth hide the frames and controls; the Path stat tiles print; a nothi file prints the open folder tab only (a printed file is the tab on screen). Dark variants of nothi and poth are a follow-up.

## 1b. The public homepage's theme (H1)

The homepage in `homepage/` is a **separate, static** site: it has no Tailwind, no shadcn and no
theme switcher — it has its own CSS variables in `homepage/css/site.css` and one fixed look
(the government-portal one). The values below are the ones the prompt fixes; the ports'
`tokens.css` is a different file and the two do not share variables.

| Token | Value | Where it is used |
| --- | --- | --- |
| `--green` | `#0b6e4f` | the header, the menu bar, the buttons — the DSCC green |
| `--green-dark` | `#08513a` | the hover of the green, the footer's top edge |
| `--gold` | `#f2a900` | the accent: the "sign in" tab, the icons of the service cards |
| `--red` | `#c62828` | the notices and the dates |
| `--bg` | `#f7f9f8` | the page's background |
| `--surface` | `#ffffff` | the cards and the panels |
| `--ink` | `#16211c` | the body text (AA on `--bg` and on `--surface`) |
| `--ink-soft` | `#4a5a53` | the secondary text |
| `--line` | `#dde5e1` | the borders |
| `--radius` | `12px` | the cards' corners |
| `--wrap` | `1160px` | the width of the content column |
| `--font-bengali` | `"Noto Sans Bengali", "Noto Sans Bengali UI", "Lohit Bengali", sans-serif` | the only font; the two `woff2` files are **bundled** in `homepage/assets/fonts/` (no Google Fonts link) |

The fonts are `Noto Sans Bengali` Regular and Bold as `woff2`, with `font-display: swap`. The
homepage has **no dark theme and no theme switcher** — it is a public page with one look.

The icons are **inline SVG** written for this project (`js/site.js`, the `ICONS` map); there is
no icon library and no third-party artwork. The header shows the DSCC emblem
(`homepage/assets/logo.png`, supplied by the human, 2026-12-08).

## 2. Typography

- Font: **Hind Siliguri** (Bangla + Latin) 400/500/600/700; fallback Noto Sans Bengali, system-ui. Load via `@fontsource` packages (no runtime Google dependency in production).
- Sizes: page title 26–30, card title 15.5, body 15, small 12.5 (minimum).
- Never use legacy Bijoy/SutonnyMJ encodings; all Bangla is Unicode.

## 3. Language

- Switch `বাং | EN` in the top bar; saved to user preference. Default `bn` for citizens and new staff.
- All strings through `t()`. Namespaces per feature (`dashboard`, `vehicle`, `person`, `application`, `finance`, `rbac`, `common`, `validation`, `nav`).
- `src/shared/i18n/format.ts`: `formatNumber` (Bangla digits when bn, Indian grouping 12,34,567), `formatMoney` (`৳ ১২,৫০,০০০`; compact `৳ ৩.৩৬ কোটি` / `৳ 3.36 cr`), `formatDate` (bn month names), `formatPlate`.
- Data fields: show `*_bn` when bn, fall back to `*_en` if blank (and vice versa).
- Terms must match `docs/GLOSSARY.md`.

## 4. Layout

- **Officer Portal:** left sidebar (grouped menu built from permissions), top bar (page title, language switch, notifications bell, user menu), content max 1440 px, footer (copyright, version, theme switch).
- **Citizen Portal:** top bar only, large touch targets, Bangla first, step-by-step forms, mobile-first.
- **Field app:** full-screen camera scan, big status card (green ELIGIBLE / amber DUES / red NOT ELIGIBLE / dark REVOKED), offline badge.
- **Verify page:** retired in R2.2 (the old address answers 410 Gone); a QR link asks for a staff sign-in.
- Breakpoints: sidebar collapses to top scroll menu < 820 px; grids stack < 600 px.

## 5. Page map

### Officer Portal

The menu is grouped by **module** (X3.5, `apps/officer/menu.ts`). On wide screens a group's name opens its landing page (`/modules/<module>`: key counts and links); the chevron hides its pages (kept on the device). An empty group is not shown (a module with no page yet is not shown at all).

| Menu group (module) | Pages | Permission |
| --- | --- | --- |
| — | Dashboard · Zone dashboard · Map view | `page.dashboard`, `page.zone_dashboard`, `page.map` |
| Registration | Applications · My approvals · Appeals · E-rickshaw profiles · Registrations · Owner and driver profiles | `page.applications`, `page.approvals`, `appeal.decide`, `page.vehicles`, `page.owners`, `page.drivers` |
| Driving licence (X6.1, X6.2) | Driving licence entry (`/driving/counter`) · Driving exam (`/driving/exam`) | `application.create_counter`, `appointment.schedule` |
| Police fitness | Fitness inspection · Police dashboard and map · Bookings · Slots · Divisions · Checklist | `page.fitness`, `page.police_dashboard`, `page.police_bookings`, `slot.manage`, `division.manage`, `settings.police.fitness` |
| Traffic enforcement | File a case (`/enforcement/new`) · Accidents (`/enforcement/accidents`) · Field & enforcement (cases). Citizens: "মামলা ও জরিমানা" (`/citizen/cases`) | `violation.record`; `accident.record`, `accident.manage` or `case.view`; `case.manage` or `case.view` |
| Manufacturer | Chassis review · my models, chassis, import (manufacturer accounts) · Chassis master | `page.chassis_review`, `page.manufacturer`, `chassis.view` |
| Garage and charging | Garages & charging | `page.garages` |
| Licensing | Licences · Appointments · Places · Checklists · Templates · Committee work | `page.licences`, `page.appointments`, `appointment.manage_places`, `page.checklists`, `checklist.manage_templates`, `page.committee` |
| Finance | Revenue · Payments · Counter · Refunds · Reconciliation · Counter day · Mushak | `page.revenue`, `payment.record_counter`, `reconciliation.manage`, `finance.mushak_view` |
| Reports and dashboards | Reports | `page.reports` |
| Administration | Users · Roles · Committees · Geography · Offices · Settings · Audit · Login history | `page.users`, `page.roles`, `committee.manage`, `page.settings`, any settings change permission, `page.audit`, `audit.view` |

**Settings hub (`/settings`, X3.5):** one tab per module with its cards and registry settings; it opens only for who may change a master setting. **City identity (X2.5):** every text that names the corporation is a variable (`{{cityName}}`, `{{cityShort}}`, `{{cityCode}}`) filled from `GET /api/v1/core/city/`; the logo (uploaded or bundled), the page brand and the map centre follow the same settings; edit them under Settings → City identity.

**Reports (W11.1):** the reports page lists saved definitions and fixed reports. The builder selects an accessible dataset, bilingual columns, supported filters, and a period; it can run and show totals, save/update/delete, and share a definition within the organisation. Export actions require `report.export` and display asynchronous status plus a download link when ready. Fixed reports include forms outside the system, Mushak register, and revenue by payee/channel.

**Manufacturer production and quota (X5.5):** the page `/reports/manufacturer-production` (Reports → Manufacturer production and quota) holds two tables. The first is the production against quota: one row per manufacturer and model with the model's own status, the licence number and status, the valid-until date, the quota total / used / remaining and the chassis counts (created, approved, sold, registered); six tiles above it carry the totals. The second is the chassis ↔ registration list: chassis number, manufacturer, model, status, sale date, buyer NID, registration number, owner name and NID, zone and ward. A blank cell means the fact is not there (a model without a licence has no quota; an unsold chassis has no sale date; a chassis whose sale was closed has neither a sale date nor a buyer NID). The DSCC sees every manufacturer and a manufacturer sees only its own rows; nobody else sees these tables at all, because they carry the NIDs. The same rows are available in the builder as the dataset **MODEL_LICENCES**, which can be saved and exported; the builder's filter panel offers the licence status and the model status as two separate filters.

**The thirteen pre-built reports (X8.1):** the reports page lists them as a **numbered catalogue** with each report's title and description; a report the caller may not run is not in the list. Each opens on `/reports/fixed/{key}` — **one** page for all thirteen: the filter bar on top (the period, its range, the zones, the wards, the module and the status — only the filters that report accepts), the **totals tiles**, and the rows in a table whose headers carry the report's own bilingual column labels. The export panel queues an XLSX, a CSV or a PDF **with the filters the screen used**, polls until the file is ready and then offers the download. A report with no rows says so instead of showing an empty table. The module and the status **narrow** the rows: a report knows its own module, so asking for another module's rows gives an empty report (ADR-X62).

### Citizen Portal
Home (my e-rickshaws, dues, alerts) · New application · My applications (track, clarify, appeal) · My e-rickshaw (plate, QR, Blue Book download, drivers, garage) · Pay dues · Receipts · Complaints · Profile.

## 6. Profile pages (required fields)

**E-rickshaw profile:** photos; Registration/Licence No.; plate (zone colour); QR; status chip; zone; ward; chassis, motor, controller no.; manufacturer & model; capacity; colour; year; insurance; first registration date; valid until; economic life end; Blue Book no.; this year's fitness (cert no., issue date, valid until, countersigned by); renewal due date; licence/registration renew date; arrears; **owner** (name, NID in full, address, mobile, occupation, total vehicles); **garage** (name, location mini-map, ward, charging, *garage owner is vehicle owner* yes/no); **drivers** per shift (name, driver no., NID in full, age, BRTA licence, family status, present & permanent address, education, *driver is owner* yes/no); timeline.

**Owner profile:** identity block; all vehicles (plate, zone, status, dues); 5-limit meter (amber at limit, red above); garages owned; drivers employed; totals paid/outstanding; applications; cases.

**Driver profile:** driver no.; ID card status; identity; age; blood group; family status; addresses; education; training; current vehicles & shifts; history; offences; owner link.

**Built in P2.4:** `/vehicles/:id`, `/owners/:id`, `/drivers/:id` follow the lists above. Parts owned by later phases (registration, fitness, dues) show "—" with the phase that fills them. Out-of-scope vehicles appear only as "+N in other zones". The 5-limit meter is neutral below the limit, amber at it, red above it, always with text. Badges: Owner-driver, Owns a garage, Garage owner = vehicle owner. Print: A4, no sidebar or top bar, "printed by … on …" line.

## 7. Components (shared)

**P2.4:** `Timeline` (`shared/components`, icon per kind, bn/en times, "load more"), `GlobalSearch` (top bar, Ctrl/⌘+K, grouped results, arrow keys + Enter; a full NID goes in a POST body only; labelled "সর্বত্র অনুসন্ধান" so it never clashes with list search buttons).

`KpiTile` (value, label, delta, onClick → drill-down drawer) · `ZoneSwatch` · `PlateBadge` (bn/en, zone colour) · `StatusChip` (maps enum → colour + label) · `DataTable` (TanStack; server pagination, column chooser, export) · `Timeline` · `FileUpload` (drag-drop, type/size check, progress) · `NidValue` (the NID in full with a copy button, X2.1) · `Can` · `EmptyState` · `ConfirmDialog` (typed reason for reject/cancel) · `Drawer` · `EChart` presets (bar, line, stacked by zone) · `BaseMap` + layers.

## 8. Dashboard (P5.2) content

**As built:** `/` (admin dashboard), `/zones/:code` and `/zone-dashboard` (zone dashboard, straight to the user's only zone), `/dashboard/list/:kpi` (every row behind a KPI). Layout: headline that states the finding ("N% of registered e-rickshaws are legally eligible") with "as of"; filter bar; seven KPI tiles (each opens a drawer with the first ten rows and "View all" to the full list with the same filters); compact zone map and zone cards (swatch, registered vs quota bar, eligible, observed, revenue; the card filters the dashboard); four charts (daily revenue, collection by channel, application pipeline as horizontal bars, new registrations); "waiting for my approval" (needs `approval.act`) and alerts and activity. Filters live in the URL (`zone`, `ward`, `capacity`, `period`, `from`, `to`; defaults left out) so views are shareable and survive a reload; auto-refresh every 60 s (paused while the tab is hidden) plus a Refresh button. Revenue tiles and charts are hidden when the API sends no revenue (no `page.revenue` / `report.revenue`) and carry the "Interim" label until payments exist. **Chart conventions:** `shared/charts/EChart.tsx` (ECharts, SVG renderer, lazy-loaded), option builders in `shared/charts/options.ts` take colours from the theme CSS variables and numbers through `format.ts` (Bangla digits in axes and tooltips); every chart has a text summary and a "show data" table; the drawer rows and tables never use colour alone.

KPI row: Registered · Legally eligible · Operating now (observed, 2 h) · Revenue (period) · Applications in review (+ SLA breaches) · Owners above 5 · Suspended/penalised. Then: zone map + zone cards (registered vs quota, eligible, revenue); daily revenue; collection by channel; application pipeline; my approvals inbox; alerts & recent activity. Filters: zone, ward, period (today / 7 days / month / FY / custom), capacity. Every number drills down.

## 9. Accessibility & quality

Labels on every input; keyboard reachable; visible focus ring (`--accent`); 44 px targets; colour never the only signal (chips carry text); charts have text summaries; forms show errors inline in the active language; empty, loading and error states for every list.

## 8. Map layers (`src/shared/map/`)
`BaseMap` = Leaflet on OpenStreetMap tiles (`VITE_MAP_TILE_URL`; public OSM only in development), attribution "© OpenStreetMap contributors" always visible, fit-to-bounds. Layer styling comes from the data, never hard-coded colours except the two fixed signals: **zones** — outline and 25% fill in the zone colour, area-code label; **wards** — 20% fill in their zone's colour, selected wards drawn with a thick black outline and 55% fill; **routes** — 4 px line in the zone colour; **restricted roads** — red `#D62839`, dashed (`8 6`), 4 px; **slow areas** — amber `#C98A00`, dotted outline, 35% fill. SAMPLE data always carries a visible "নমুনা / Sample" badge. A zone colour must keep white text at ≥ 4.5:1 and must not equal a status colour (`#1A8F5A`, `#C98A00`, `#D62839`).

### Map view (`/map`, P5.3)
Defaults on: zones, zone badges, garages, approved routes, restricted roads. Off: wards, charging, parking, slow areas, heat, scans. Badges show `registered · eligible · operating now (observed)` with the zone colour only on the border. Garages are clustered markers (capacity, ⚡ when charging); routes use the zone colour, restricted roads are red dashed, slow areas amber dotted; heat runs blue to red; scan points fade with age and are red when out of zone or on a restricted road. Choices are stored in the browser (`dscc.map.layers`). The GPS layer is shown disabled with a hint. On phones the layer control is collapsed behind one button. The legend footer says production needs its own tile server.

## 9. Versioned settings (rules, fees, calendar)
Every change opens the same dialog: **effective date + Gazette/approval reference + reason**, then a **dry-run summary** from the server (which version ends when, which starts, open deadlines that would move) and only then **Confirm**. The date picker starts at today for administrators; only a super administrator can pick a past date (and is warned). A version that started today can be changed from tomorrow. Rule value inputs are generated from the rule's JSON Schema (number, switch, select, comma list, object fields). Amounts use `formatMoney` (৳ ৮,০০০); pending DSCC fees show "নির্ধারণ বাকি" and cannot be billed. The calendar shows 12 months (Friday/Saturday shaded, holidays red, special working days green, today outlined, past days locked).

## 10. Wizard pattern (counter application, reusable for the Citizen Portal)
`/applications/drafts/:id/:step` with six steps (owner, vehicle, zone & garage, drivers, documents, review & submit). One `Wizard` container owns the step data: each step is a controlled component receiving `{draft, value, info, saving, onChange(data, {save})}`. **Save and continue** stores the step and moves on only when the step is valid; the open step also autosaves every 30 seconds while it has edits; there is deliberately **no save on blur** (a blur handler that disables the Next button swallows the first click). The stepper marks complete steps and keeps later steps unreachable until every earlier step is valid; opening `/applications/drafts/:id` goes to the first incomplete step (resume). Server errors (`{code, field, message_bn, message_en}`) are shown in red, warnings (flags) in amber, always with text. Forms that normally create a record (`PersonForm`, `VehicleForm`, `PlaceForm`) are reused through `embedded` options and an `onSubmit` callback so nothing is created before submit; the NID field is `NidInput`; the saved summary shows the NID in full (X2.1). After submit the confirmation page shows the application number and decision date and a browser print view; a draft id that is no longer a draft redirects to the read-only application page.

## 11j. Manufacturer application and speedometers (X5.1)
The citizen's manufacturer application shows, once the form is open, three cards (company with a map pin and latitude/longitude fields, owners and directors, first model), each with its own Save; refused fields are named under the card. Documents and submit follow. After the submit, the applicant, the officer's review page and the committee round show the same labelled read-only view (`features/manufacturing/components`). The menu's Manufacturer group has **BUET-approved speedometers** (`/speedometers`, `page.speedometers`): add, edit, switch off, open the certificate.

On the committee round page (X5.2) the final approval asks for the model quota and lists what still blocks it (visit, checklists); Approve stays off while blocked. The member-secretary marks the visit done or not held from its day. A paid application shows an **Issue** panel on the officer's review page (`manufacturer.issue_licence`): company, model, quota (typed when the committee set none) and login e-mail. The applicant sees which e-mail the company login was sent to.

## 11k. Driving licence: the learner permit (X6.1)
The citizen's driving application (`/licence-applications/:id`) shows two cards — **personal** (name in Bangla and English, father, mother, mobile, e-mail, blood group) and **address** (address, ward, thana, district, post code) — each with its own Save. The blood group is a **select** whose choices come from the server's options (`/driving/citizen/options/`), never from the browser. A refused field is named under its card (the server's `data.fields`, e.g. `personal.blood_group`). Once the form is closed the same sections are shown read-only.

**Officer (the review page, `/approvals/:id`):** the applicant in full (ADR-X01), the two form sections read-only, then two driving panels — **NID check** (the mock portal's result, what matched, what did not, the papers still missing, the flags) and, once it is issued, the **learner permit** (the number, the valid-until date and a **Download** button for the PDF). The approve / return / reject moves are the shared ones.

**Counter (`/driving/counter`, `application.create_counter`):** one page in three steps — the applicant's identity (NID, date of birth, names, parents, mobile, e-mail), the two form sections (personal — which carries the **blood group** as a select, the same one the citizen's form asks — and address), then (after the application is created) the papers and the **Submit** button. The payment is not taken here: the counter panel of X2.3 records it, and the page says so. The blood group is asked **once**: it belongs to the driver's profile, not to the person's identity, so the counter does not ask for it separately from the form.

## 11k-2. Driving licence: the exam (X6.2)
The examiner's screen (`/driving/exam`, `appointment.schedule`) lists the driving applications waiting for an exam — the number, the applicant's name and the state — and each row opens the exam. The panel shows the **rules in force** first, because they decide what may be done: whether the learner permit is still valid, the attempts made and the cap, the retake wait, and the pass mark. Under them, the booking: the date, the time and the centre of the booked exam, or **Give a time** — a **slot** picker (the open `DL_EXAM` slots, each with its date, its time and how many places are taken) and **Book the exam**. A booked exam offers **Cancel the booked exam**, which asks for a reason and gives the place back.

The **result** section lists the signed `DL_EXAM` score sheets of the application — each with its link to the sheet and, next to it, **Record the attempt** — and, when an exam is booked, **Record an absence**. A sheet is recorded once; the attempt cap and the wait are enforced by the server, and the panel says when the next attempt may be made.

The score sheet itself is the shared checklist screen of X3.3: the examiner fills the three parts (written, oral, practical), and the parts' marks are decided against `DL_EXAM_PASS_PERCENT`.

## 11k-3. Driving licence: the issue and the lifecycle (X6.3)
The issuing officer has no screen of their own: the decision is made on the **shared review page** (`/approvals/:id`), where the chain's `DECISION` step offers the usual approve / return / reject. A rejection needs a reason and **rejects the application**; the learner permit stays valid (ADR-X54).

**The driver profile** (`/drivers/:id`) gains a **DSCC driving licence** section beside the licence and training one: the licence's number and its expiry date, with an **expired** chip when the date has passed and a **suspended** chip when the licence is suspended. A driver who holds no driving licence sees a plain line saying so — the section never hides the absence.

The licence itself has its own profile page (`/licences/:id`, the X3.1 one) with the photo, the QR and the **file a case** button (the X4.1 one). The QR on the licence's PDF resolves to that page; scanning it as the police opens it directly.

The **retired** driver card no longer appears in the type pickers (the inbox's and the policy editor's): the type cannot be created any more. The old cards' own PDF still opens for the staff who may read it.

## 11k-4. Garage and charging point licence: the application and the verification (X7.1)

The citizen's garage application (`/licence-applications/:id`) shows the module's own form as
**five cards**, each with its own Save and each saving on its own:

1. **What you apply for** — the two ticks (**Garage licence**, **Charging point licence**) and
   how the premises are held (owned or leased, the document number). The ticks decide the rest
   of the form: the **garage** card and the **charging point** card appear only when their tick
   is on, and the **fire safety and batteries** card is always asked for. Turning a tick on or
   off shows or hides the cards immediately — the applicant sees the form follow their ticks.
2. **The premises** — the name in Bangla and English, the pin on the map (latitude and
   longitude), the address, the area and the address line. A manual ward needs a reason.
3. **The garage** — the capacity (how many e-rickshaws it holds) and the trade licence number.
4. **The charging point** — the number of chargers, the power of each in kW, the type (a **select**
   whose choices come from the server's options, never from the browser), the legal electricity
   connection, the meter number, the provider, the solar and the net metering, and the
   Government's approval number.
5. **Fire safety and batteries** — the extinguishers and how many, the emergency exit, and how
   the batteries are stored and disposed of.

A refused field is named under its card (the server's `data.fields`). Each card says whether it
is saved or **not saved** — an unsaved edit is not lost by the submit, but the submit refuses to
go on while one is outstanding.

**Officer (the review page, `/approvals/:id`):** the applicant in full (ADR-X01), the garage
sections read-only, then the garage's own **NID check** panel — the mock portal's result and the
time of the check, what matched, what did not, the papers still missing and the flags. The
approve / return / reject moves are the shared ones; the gate is that every required paper is
attached.

**Counter (`/garage/counter`, `application.create_counter`):** one page in three steps — the
applicant's identity (NID, name in Bangla and English, date of birth, mobile, e-mail), the same
five form cards the citizen fills, then (after the application is registered) the papers and the
**Submit** button. The application fee is not taken on the page: the counter takes it at the
payment panel, and the page says so — the form opens after the payment.

## 11k-5. Garage and charging point licence: the site visit, the decision and the licences (X7.2)

**Garage inspector (`/garage/site-visit`, `page.applications`):** the list of the garage
applications the inspector may reach, newest first. Each row shows the application number and the
applicant's name (**in full** — ADR-X01), the state as a chip, and what the application asks for:
a **Garage licence** chip, a **Charging point licence** chip, or both. **Open the visit** expands
the two shared X3.3 panels under the row: the **appointment panel** (the booking of the visit to
the premises) and the **checklist panel** (the site's own checklist — the garage one, the charging
one, or both, by the ticks). A link opens the application on the review page.

**CRO (the review page, `/approvals/:id`):** the decision on a garage application. Before the
click the page says **why** the approve button is disabled — the gate failures are listed in the
same panel as the decision (the visit has not happened yet, the checklist has not passed). The
gates are `VISIT_DONE` and `CHECKLISTS_PASSED`.

**The licences:** the licence fee is invoiced after the decision — one invoice carrying the lines
`GAR_LIC` and/or `CHG_LIC` by the ticks. The applicant pays it on the citizen's application page
(the shared payment panel). When it is paid the licences are issued: one per kind asked for, each
with its number and its 12-month last day, and the garage and the charging point appear in the
**Garages & charging** register (`/garages`) with their number and their last day.

**On the officer's lists:** a vehicle at a garage whose licence has ended is **flagged** on the
vehicles list (`garage_licence_expired`, with the last day beside it), and the garage itself is
**not offered** to citizens or to the application forms any more.

## 11k-6. The garage licences in the registration and on the map (X7.3)

**The garage register (`/garages`, `page.garages`):** each garage shows its **licence number**
where the approval number used to be, with the **licence status** beside it (active, suspended,
expired, cancelled, or "no licence") and the **free places** it has. The licence number is
**read-only** — a garage's licence comes from the licence application (X7.1–X7.2), never from
the form.

**Adding a garage is gone.** The "add garage" button and the manual creation of a garage are
**retired** (REVISION_X §2 item 6): the endpoint refuses a hand-made garage
(`GARAGE_CREATION_RETIRED`). A garage now appears only when its licence is issued. A **charging
point** and a **parking area** are still added by hand.

**The picker** (the garage step of the registration wizard, the counter's garage step and the
"change garage" panel on the review page) offers only the garages that are **licensed and not
full** — a garage whose licence is suspended, cancelled or expired, or that has no free place,
is not offered. A typed `garage_id` cannot slip past the picker: the step refuses it with
`GARAGE_LICENCE_INACTIVE`. For an **online citizen** the refusal is **neutral** — the message
says only that the garage cannot be chosen, and never says whether the garage holds a licence.

**The map:** the garage markers are coloured by the **licence** — the zone colour when the garage
has one, otherwise the map's base blue `#1f6fd1`; a **suspended** licence is amber `#b45309` and an
**expired**, **cancelled** or missing licence is grey `#6b7280` (the legend's "unlicensed"). The
tooltip carries the licence number, or "লাইসেন্স নেই" when there is none. A charging point shows
its own charging licence the same way.

## 11a. Manufacturer portal (W4.1)
A "Manufacturer" menu group (shown only with `page.manufacturer`): **Licence and models** (X5.3: the company licence with Renew, each model with its quota and what is left, Apply for a new model / a larger quota, the company's applications; an application page with payment, the model or quota form, papers, submit and withdraw; apply buttons need `manufacturer.apply`), **My chassis** (drafts with what is still missing, edit, delete, five photo slots, submit one) and **Import chassis list** (template, check, import as drafts, submit a batch). A licence banner on each page turns red when the licence is expired or suspended. Settings → Manufacturers & models (DSCC) takes the licence, its date and the allowed seats.

**X5.4:** a new chassis asks for the speedometer number and the plate photo in the same dialog; Save stays disabled until every part number is there. An approved chassis row offers **Record sale** (code or buyer NID), **New sale code** and **Print invoice again**; the code appears once, large, with the invoice download. A frozen chassis says so and offers no sale. The officer's chassis page shows a frozen banner with **Unfreeze** (a reason is required), the sale history and the part numbers; the list filters on Frozen. The inspection panel has **Parts match**: the plate photo and one Matches / Differs pair per recorded number; one that differs turns the preview to fail, and a pass waits until all are answered.

## 11b. Chassis review (W4.2)
Menu item **Chassis review** (`page.chassis_review`, in the Manufacturer group). Tabs **Verification** and **Approval** appear for the permissions held (one step only: no tabs). Pick a batch, tick rows or "select all", write a reason when returning, rejecting or disapproving, then act. The manufacturer's chassis page shows the reviewer's reason on returned and rejected rows.

## 11c. Application tracker (W5.1)
Citizen application page (`ApplicationDetailPage`) shows the **Tracker** (`features/citizen/components/Tracker.tsx`): the current status label and the next action (bn/en from the API, `data-testid="next-action"`), then one list item per stage with its state (done, current with `aria-current="step"`, waiting); skipped stages are not listed. An open payment stage has a **Pay** link to `/dues/<invoice>/pay`. No officer names, no internal notes. Status labels for all 20 statuses live in `features/applications/states.ts` and the `applications`/`citizen` locale files (bn + en). The 30-working-day clock (received on, due on, days left) shows once it has started.

## 11i. Handover at the collection desk (W7.2)
The Collection task's review page (`/approvals/:id`) shows **Handover to the owner** instead of the decision panel: choose SMS or Email (contacts in full; a channel the owner has no contact for is disabled), **Send the code**; then tick what is handed over (only printed documents and the Blue Book are listed), add other items if any, type the code the owner tells and press **Verify and hand over**; **Send a new code** and **Cancel the handover** are there too. After delivery the page shows the log (items, who, when, channel, new and wrong codes). The step cannot be approved in any other way.

## 11h. DSCC verification and CRO screens (W7.1)
The review page (`/approvals/:id`) of the DSCC steps now has, under the decision panel: **Decision clock** (fee paid on, decide by, working days left; amber at 5 or fewer, red when overdue; "not started" before the fee is paid), **Automatic checks** (each check with its result, a note of when they last ran and **Run the checks again** for the officer who holds the task), **Garage** (**Change garage**, only at the DSCC verification step and for the verification officer: search an approved garage, give a reason; a note says the zone follows the garage) and, at the bottom, the **Status history** with who moved the application and why. The citizen never sees these panels.

## 11g. Fitness renewal, police dashboard and map (W6.3)
Citizen: **My e-rickshaws** shows a fitness line per vehicle (valid until, ending soon with the days left, or expired in red with an alert that the vehicle may not operate) and a **Renew fitness** button from the start of the window; with a renewal open it shows its number as a link to the application page (the tracker, the fee and the booking panel are the existing ones). Officer: **Police dashboard** (`/police/dashboard`) has tiles for bookings (waiting links to the booking list), inspections, the countersign queue, the fitness states of the fleet and open renewals, a table by division, and a note that cases come later; **Police map** (`/police/map`) shows division outlines, inspection places (a "P" marker) and garages as circles sized by vehicle count and coloured by the worst fitness state, with checkboxes for the states (at least one stays on); colour is never the only signal (tooltip and popup list the counts). **Police divisions → Inspection places** has latitude and longitude fields per place.

## 11f. Inspection screen and checklist (W6.2)
The inspection page (`/fitness/inspections/:id`) opens with the "Application and checks" panel: application, booking, a table of manufacturer value against applicant value (a differing row is tinted and labelled "Differs", a missing manufacturer record says so), the documents as a gallery with the viewer, the NID in full, the violation history ("not available yet" until W10), three tick boxes (documents genuine, NID matches, chassis and motor match) and notes; the checklist follows. **Complete inspection** stays disabled until the three ticks are given. The checklist editor (`/police/checklist`, `settings.police.fitness`) lists every version and publishes a new one copied from the current one. Citizen Form-4 download: API only for now (gap).

## 11e. Form-1 (W5.3)

The wizard steps are the Schedule I items: Owner (items 1–10: Bangla name, English name, parents, birth date and age, present and permanent address with area → ward → zone, education with "Other" text, NID), Vehicle (items 11–15: the chassis picked from the approved list fills manufacturer, model, seats and motor; insurance policy; the **battery** panel with serial and capacity), Zone & garage (list and map), Drivers, Documents (NID copy, two photos, **signature picture**, and at the counter the signed paper form and receipt number) and Review & submit. Each address (present and permanent, owner and driver) has the area, the ward and **Full address (পূর্ণ ঠিকানা)**, written in Bangla; Form-1 prints "full address, area, ওয়ার্ড নং N". A Bangla field that holds Latin letters shows "Write this in Bangla" under the field. A picture that is too small is refused with its size and the minimum; a blurred one gives a yellow warning. After submit the application page (citizen and officer) shows **Form-1 (PDF)**, the Schedule I layout in Bangla with the NID in full.

## 11d. Buy Form (W5.2)

Citizen: **Apply** shows the type and the basic details (prefilled from the profile), then the **Buy the form** page (`/apply/:id/pay`): the form fee with its VAT/Tax breakdown, "Pay online" (the payment page) and, in mock mode, a test button. Paying issues the application number and opens Form-1 at `/apply/:id/vehicle`; a bought form never shows the payment page again. The detail page shows "Download the form receipt" (Bangla and English on one page, with the application number). Officer: **New counter application** is now the **Sell the form** dialog: type, basic details, then cash with the paper receipt number, a pay order (number, date, bank, branch), or (with `form.mark_legacy_paid`) a paper form sold before the system with a required remark; the wizard opens after the number is issued. The report page `/applications/forms-outside-system` lists the paper forms.

### 11d. Next step and tracker (X9.4)

- **Next-step box** (`NextStepBox`): the title, the sentence, the amount and day (a fee) or the booked day and place (an appointment) and one button. A box for something that waits for the citizen has a warm border; waiting for the office, the police or the committee has none and **no button**. The words come from the server (`next_step`); a screen never keeps its own status list.
- **Tracker**: the steps in a row from the `md` width and one under the other on a phone (360 px); each step has a mark (✓ done, ● now, ○ later, ! needs attention, skipped steps are hidden). The next-step box sits above the steps.
- **Dashboard card "আপনার করণীয়" / "Your to-do"**: only what waits for the citizen, earliest due day first, with the box's button; empty text when nothing waits.
- **Officer**: the review page shows "Waiting for" (the party and since when) and what the citizen sees.

## 11. Citizen Portal patterns (P3.1)
Mobile first (360 px): five tabs (Home, Applications, Vehicles and licences, Payments and fines, Profile), 44 px+ targets, one column, a **sticky bottom action bar** in the wizard and progress dots instead of a wide stepper. The online wizard (vehicle → zone & garage → drivers → documents → review & confirm, then payment) **reuses the counter step components** through `WizardModeProvider` (`mode="counter"|"citizen"`): in citizen mode the lookups and uploads go to `/citizen/*`, the vehicle step offers only a new vehicle, the garage step lists approved garages, the documents step drops the counter receipt and signed paper form, and drivers/review have citizen versions. Status is always a chip with text; the timeline shows only citizen-safe events and who acted as you / DSCC office / system. The payment screen says plainly that it is test mode until P4.2.

## 12. Notifications (P3.6)
A **bell** with an unread badge sits in the top bar of both portals (polls every 60 s; the menu shows the latest ten, "mark all read" and a link to the full list; opening one marks it read and goes to its page). Settings → Notifications has three tabs: **Templates** (event + channel, bn/en tabs, subject and body with character counters, clickable variable chips, live preview from the API, SMS length warning), **Event rules** (per event: audience rows with channel checkboxes and an active switch, add a rule) and **Delivery log** (filters, status chips, address in full, error and next attempt, Resend for failed/sent email or SMS). Strings are in the `notify` namespace (bn and en).

## 13. Dues, invoices and renewal cycles (P4.1)
**Payment page (W3.1):** shows who is paid (the payee), the amount broken down (lines, VAT, Tax, penalty, discount, already paid), then one 56 px button per channel in the master's order (wallet, six banks, DBBL Nexus and Card, over the counter, pay order); an online button opens the hosted checkout, the counter and pay-order buttons explain what to hand over and to whom. The staff counter page adds a pay-order form (number, bank, branch, date) and disables recording for payees the user does not work for.

**Finance operations (W3.2):** *Refunds* (list by status; an operator asks on a successful payment, an administrator approves or denies, the payout is recorded with its method and reference; the VAT part is shown), *Reconciliation* (choose channel and date, upload the statement CSV, see matched/unmatched counts, explain or link each exception) and *Counter day* (today's totals by payee and channel, count the cash, a note when it differs, close; supervisors verify the closed days of others). Revenue figures on the dashboard no longer carry an "interim" label.

**Dues & invoices** (`/revenue`, `page.revenue`): three tiles (overdue, due in 30 days, anything owed) and tabs **Overdue**, **Due soon**, **All invoices** with search, zone, seats and status filters and CSV export; invoice rows show lines, status chips (never colour alone), PDF, "Pay (test mode)" (`payment.record_counter`, only while the server is in mock mode) and Cancel (`invoice.cancel`, reason required). The vehicle profile's Dues section shows arrears, open invoices and a **12-box cycle timeline** (colour plus word: Upcoming, Open, Compliant, Overdue, Waived, Later); the owner profile shows totals. The inspection page shows the **fitness fee** panel with what blocks completion. The citizen portal has a **Dues** tab (total owed, invoice PDF, Pay in test mode); the payment step after "Confirm" now pays form fee + registration fee together.

## 14. Screens that are missing (30 Nov 2026)

- **Garages (W9.1):** the list shows capacity, charging and solar, but not occupancy or the full-garage warning; no photo upload and no approval-number field.
- **Driver licence (W9.2):** no screen at all (apply, PDF, history). The driver profile has the identity-card section, which is not the licence.
- **Enforcement (X4.1, X4.2):** filing from a QR scan, profile or search with the payer shown first; case list and page; accident list, form and detail; cases, fines and accidents panels on vehicle, owner, driver and driving-licence profiles. A recorded accident's details cannot be edited.

**Counter payments (X2.3).** The officer application screen and the approval task screen show a "Payments of this application" panel (`page.revenue`): every invoice of the application with its status (unpaid, part paid, paid), the payee and the amount, and, for an operator (`payment.record_counter`, and only for a payee they may record), "Record payment": cash with a receipt, a pay order, a bank slip, or the test mobile-banking payment in mock mode. Receipts print from the panel. The Revenue menu has "Counter payment": search the invoices still open (unpaid or part paid) by invoice number, application number, name or mobile, or by NID with the "Search by NID" button (a POST).
