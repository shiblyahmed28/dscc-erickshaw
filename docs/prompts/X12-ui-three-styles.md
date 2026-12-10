# X12 — Three switchable UI styles and an Appearance editor for admins

> Revision X · Phase X12 (7 sub-phases) · Depends on: X10.6 (current master). Independent of X10.7, X10.8, X11 and the mobile app. Run it **before** X11 and instead of X10.8's look.
> Includes the earlier single nothi redesign: its contents are folded in here.

**Design references.** Open both in a browser; they are the contract.

| File | Style | What it shows |
| --- | --- | --- |
| `docs/mockups/poth-ui-mockup.html` | **পথ (Path)**, the new main style | 7 screens: dashboard, application inbox, register, citizen, homepage, **Appearance editor**, design rules |
| `docs/mockups/system-ui-mockup.html` | **নগর নথি (City File)**, the alternative style | 6 screens, including its design rules |
| today's app | **classic** | stays exactly as it is |

| ID | Title | Model | Review |
| --- | --- | --- | --- |
| X12.1 | Style framework: three styles, switch, admin default, user choice, tokens, fonts | Sonnet 5.5 | self |
| X12.2 | Appearance editor in Master settings (colours, fonts, radius, contrast gate, preview, versions) | Sonnet 5.5 | ★ independent session (it writes CSS that every user loads) |
| X12.3 | Shells for nothi and poth (menus, top bars, citizen and field layouts, login and error pages) | Sonnet 5.5 | self |
| X12.4 | Nothi officer screens (ledger, stamps, registers, file view with নোটশিট) | Sonnet 5.5 | self |
| X12.5 | Poth officer screens (dashboard with the transit line, split inbox, faceted registers, command search) | **Opus 5.5** | ★ independent session |
| X12.6 | Citizen portal and homepage in nothi and poth | Sonnet 5.5 | self |
| X12.7 | All styles end to end, print, docs, `/audit-phase X12` | Sonnet 5.5 | the audit |

---

## 0. Shared part (read for every X12 sub-phase)

### 0.1 Why

At the DSCC demonstration, all seven bidders showed the same look:
- a green sidebar;
- rounded cards with soft shadows and colourful number tiles;
- an icon in a tinted square in front of every menu item;
- the same fonts.

That is the default output of AI tools with shadcn/Tailwind. X12 adds two designed styles and lets DSCC choose:

- **পথ (poth)**, the main one: modern and calm, borrowing from wayfinding and transit signage.
  - Charcoal and signal yellow.
  - Every workflow is drawn as a **transit line with stations**, and every zone is a coloured line.
  - A black top bar holds the modules; officers get a split inbox.
  - Fonts: Anek Bangla (wide) for headings, Noto Sans Bengali for text, Archivo for numbers.
- **নগর নথি (nothi)**: paper and ink with government file conventions (নথি, নোটশিট, সিদ্ধান্ত), sindoor red, and ruled registers.
- **classic**: today's UI, untouched.

Green appears only in the DSCC logo in poth and nothi.

### 0.2 Styles, default and switching

- **Style registry:** `classic`, `nothi`, `poth`. Each style has:
  - an id;
  - a name in Bangla and English;
  - a preview thumbnail;
  - a **token set** (colours, fonts, radius);
  - flags saying whether it has its own layouts (`classic`: no; `nothi` and `poth`: yes).
- **Attribute:** `document.documentElement.dataset.ui = 'classic' | 'nothi' | 'poth'`.
- **Classic skins:** the existing skins (`dscc`, `light`, `dark` via `data-skin`) apply to classic only. Under nothi and poth the skin switch is hidden. Dark variants of nothi and poth are a follow-up, not in X12.
- **Master settings** (group *Appearance*, admin-only):

  | Setting | Values | Meaning |
  | --- | --- | --- |
  | `UI_STYLE_DEFAULT` | `classic` / `nothi` / `poth`; starts as `classic` | the style everyone gets unless they choose |
  | `UI_STYLE_USER_SWITCH` | boolean, default `true` | users may choose their own style |
  | `UI_STYLES_ENABLED` | list, default all three | styles offered to users; the default must be in it |

- **User choice:** a server-side user preference `ui_style`, cached in `localStorage` (`dscc.ui`, wrapped in try/catch).
- **Precedence:**
  1. URL `?ui=…` (for demos; this session only);
  2. the user's choice (if switching is allowed and the style is enabled);
  3. `UI_STYLE_DEFAULT`.

  Before login (homepage, login pages), use the public config default and `?ui=`.
- **The switch:** "চেহারা: পুরোনো · নগর নথি · পথ" (look: classic · nothi · poth). Officers find it in the user menu, citizens in the footer and profile.
- **No flash of the wrong style:** a tiny inline script in `index.html` sets `data-ui` from `?ui=` or the cache before the first paint.
- **Classic must not change.** Every existing test passes untouched under classic. Any visual difference in classic is a bug.

### 0.3 Tokens: one contract for all styles

All three styles use the **same semantic tokens** that components already use: `--bg`, `--surface`, `--ink`, `--muted`, `--brand`, `--side`, `--side-ink`, `--top`, `--top-ink`, `--line`, `--soft`, `--accent`, `--good`, `--warn`, `--bad`, `--radius`, `--font-sans`.

Add these, with a classic value equal to today's:
- `--font-head`, `--font-num`;
- `--signal`, `--signal-ink` (poth's "now/this" highlight);
- `--primary-ink`;
- `--z1`…`--z5`: a zone fallback only; zone colours stay data (`geo_op_zone.colour_hex`).

Each style sets them in `[data-ui='<id>']`. The **Appearance editor (X12.2) overrides the same tokens** per style. So:
- no component may hard-code a colour (the existing grep test stays);
- a structural difference (different JSX) is allowed only where §0.5 says.

### 0.4 Fonts

Self-host all fonts; no Google Fonts at runtime. New packages allowed **only** for fonts: `@fontsource-variable/anek-bangla` (or `@fontsource/anek-bangla`), `@fontsource/noto-sans-bengali`, `@fontsource-variable/archivo` (or `@fontsource/archivo`), `@fontsource/tiro-bangla`, `@fontsource/ibm-plex-mono`. If a package does not exist, put the woff2 files in `src/assets/fonts/` with `@font-face` rules, and record that in an ADR.

| Style | Headings | Text | Numbers and IDs |
| --- | --- | --- | --- |
| classic | today's (Hind Siliguri) | today's | today's |
| nothi | Tiro Bangla | Anek Bangla | IBM Plex Mono |
| poth | Anek Bangla, `font-stretch: 112%`, weight 650 | Noto Sans Bengali | Archivo, tabular |

Load a style's fonts only when that style is active (dynamic import of the font CSS), so classic users do not download them.

### 0.5 Where JSX may differ by style (`useUiStyle()`)

Only these places may render different JSX per style; each keeps a test for every style it branches on:

- **Layouts:** officer, citizen, field, login and error.
- **Officer dashboard:** nothi ledger and "আমার টেবিল"; poth stats, transit line, work list and zone lines.
- **Application and licence-application detail:** nothi file view with নোটশিট; poth split inbox detail with the action bar.
- **Application list:** poth split inbox (list and detail side by side); nothi register.
- **Register pages:** nothi filter sentence; poth facet column with applied chips.
- **Citizen home:** nothi ticket and route line; poth yellow "এখন আপনার কাজ" card and vertical journey line.
- **Homepage:** a stylesheet per style.
- **`KpiRow`:** nothi `Ledger`; poth `StatRow` with sparklines.

Everything else differs by tokens and CSS only.

### 0.6 Rules for all X12 work

- **Master only.** No business logic changes. The same data, actions and permissions in every style. The allowed backend changes:
  - the settings;
  - the user preference;
  - the public config values;
  - the appearance-theme model and its endpoints (X12.2);
  - a Bangla calendar helper if needed.
- **Accessibility in every style and every admin colour choice:**
  - AA contrast; the editor enforces it (X12.2);
  - visible focus;
  - 44 px touch targets in the citizen portal;
  - full keyboard use (split inbox shortcuts must not steal typing focus).
- **Phones:** no horizontal page scroll at 360 px; wide tables scroll inside their own box.
- **Never weaken a test.** Classic tests stay as they are. New styles get their own tests.
- **Docs:**
  - `docs/UI_GUIDE.md`: one part per style, the token contract, the editor;
  - `docs/DECISIONS.md`: ADRs;
  - `MANUALS.md`: switching styles; the Appearance editor for admins;
  - `CHANGELOG.md` `[X12.n]`, `TODO.md`, `STATUS.md`, `CONTEXT_CLAUDE.md`.
- **Commit** footer `Refs: X12.n`; push; `/handoff`.

### 0.7 Verify (every X12 sub-phase)

```bash
make test-be && make test-fe
make lint
make e2e                          # classic, full suite, must stay green
make e2e-style STYLE=nothi        # added in X12.1: the smoke specs with ?ui=nothi
make e2e-style STYLE=poth
make ci
```

---

## X12.1 — Style framework

**Goal.** Three styles exist and can be switched by default setting, user choice and `?ui=`. Nothi and poth have their tokens, fonts and base elements, so the whole app already changes colour, type and shape. Layouts come in X12.3.

**In:**
1. **Backend:**
   - the three settings in §0.2 (registered, seeded, count tests);
   - the default and the enabled list in the public config;
   - the user preference `ui_style` with `GET/PATCH /api/v1/iam/me/preferences/` (or the existing preferences endpoint), for staff and citizens, audited, validated against `UI_STYLES_ENABLED`.
2. **Frontend:**
   - a style registry (`src/shared/style/styles.ts`), `UiStyleProvider` and `useUiStyle()`;
   - the inline pre-paint script;
   - the `UiStyleSwitch` component (radio with three small previews);
   - font loading per style (§0.4).
3. **`tokens.css`:**
   - add the new tokens with classic values equal to today's;
   - `[data-ui='nothi']` and `[data-ui='poth']` blocks with the palettes from the mockups' design-rules screens;
   - under these two, `data-skin` is ignored.
4. **Base elements per style, CSS only:**
   - `ui/button`: poth primary charcoal, signal button yellow with dark text, secondary white with a border; nothi as its mockup;
   - `ui/input`, `ui/tabs`, `ui/dialog`, `ui/sheet`;
   - `StatusChip`: poth a soft pill with a dot; nothi a stamp;
   - `PageHeader` with an optional crumb or kicker and the heading font;
   - `DataTable` density and header style;
   - `EmptyState` and `ErrorState`;
   - focus ring: poth 2 px ink plus a yellow halo.
5. **`make e2e-style STYLE=…`:** a Playwright project that runs the smoke specs (sign-in, dashboard, one register, one application detail, citizen home) with `?ui=STYLE`.

**Done when:**
- `?ui=poth` and `?ui=nothi` change the whole app's look with nothing broken.
- Classic is pixel-identical (all existing tests unchanged and green).
- The admin default and the user choice work, and the user choice follows the user to another browser.
- A style removed from `UI_STYLES_ENABLED` disappears from the switch, and a user who had it falls back to the default.

**Tests:**
- Precedence table.
- Settings validation (the default must be enabled).
- Preferences endpoint (permissions, audit, invalid style refused).
- `StatusChip` same text and tone in all styles.
- The hard-coded colour grep.
- Fonts not loaded under classic (a network assertion in e2e).

---

## X12.2 — Appearance editor (Master settings → চেহারা ও রং) ★

**Goal.** An administrator can change every colour of text and background, the fonts and the corner radius of each style, see the change live, and publish it only when text stays readable. Reference: the poth mockup, screen 6.

**In:**
1. **Model `AppearanceTheme`:**
   - fields: style id, version, status DRAFT/PUBLISHED/ARCHIVED, `tokens` (JSON: token name → value), created and published by, at;
   - one PUBLISHED per style; drafts per admin;
   - full history, with "restore this version" (creates a new draft from it).
2. **Editable tokens per style** (labels in Bangla and English, grouped as in the mockup):
   - **background and text:** `--bg`, `--surface`, `--ink`, `--muted`, `--line`, `--soft`;
   - **brand:** `--top`/`--top-ink` (poth bar, nothi rail via `--side`/`--side-ink`), `--brand`, `--primary-ink`, `--signal`, `--signal-ink`, `--accent`;
   - **status:** `--good`, `--warn`, `--bad`;
   - **shape:** `--radius` (0–18 px);
   - **fonts:** `--font-head`, `--font-sans`, `--font-num`, chosen **from the bundled font list only** (no URL input);
   - **text size:** normal or large (base 15.5 or 17 px).

   Classic: the same editor edits the `dscc` skin's tokens.
3. **Validation on the server (security):**
   - colours must match `^#[0-9A-Fa-f]{6}$`;
   - radius is an integer 0–18;
   - fonts come from an allowlist;
   - unknown token names are refused;
   - no free text ever reaches CSS.
4. **Contrast gate:** the server computes the WCAG ratios for these pairs, and **publishing is refused** below 4.5:1:
   - ink/bg, ink/surface, muted/surface, top-ink/top, side-ink/side;
   - primary-ink/brand, signal-ink/signal;
   - good/bad/warn on surface (3:1 for large or bold status text).

   The editor shows the same numbers live (mockup).
5. **Serving:**
   - `GET /api/v1/public/appearance.css` returns `[data-ui='<id>']{--token:value;…}` for every published theme, with an `ETag` and a version in the URL;
   - cached by nginx and the browser, and invalidated on publish;
   - `index.html` and the homepage link it after `tokens.css`, so published values override the defaults.

   A draft preview loads `appearance.css?draft=<id>` for its author only (admin auth).
6. **Editor UI** (officer portal, Master settings, `appearance.manage` to edit and `appearance.publish` to publish; admin roles only):
   - the default style picker (sets `UI_STYLE_DEFAULT`) and the user-switch toggle;
   - per style: colour pickers with a hex field each, font and radius controls;
   - a **live preview** panel: a small officer page and a small citizen card, using the draft tokens as inline CSS variables;
   - the contrast list;
   - actions: "ডিফল্টে ফেরান" (reset to the style's defaults), "খসড়া রাখুন" (save draft), "প্রকাশ করুন" (publish), and version history with restore.
   - Every save and publish is audited (old → new tokens).
7. **Logo and images tab:** a link to the existing city identity logo setting; do not duplicate it.

**Not in:** custom CSS, uploading fonts, per-organisation themes.

**Done when:**
- An admin changes poth's background, text and primary colours, sees the preview, and publishes; every user on poth sees the change after a reload, with no rebuild.
- A low-contrast choice cannot be published (the server refuses, even through the API).
- Restoring an older version works.
- Classic keeps its look unless its own theme is edited.

**Tests:**
- Validation (bad hex, unknown token, font not in the list, radius out of range).
- Contrast calculation against known pairs.
- Publish refused below 4.5:1.
- One published per style.
- CSS endpoint output and ETag.
- Draft preview visible only to its author.
- Permissions and audit.
- Editor widget tests.
- e2e: change a colour, publish, see it on another session.

**Independent review (★):** a fresh session runs `phase-reviewer` on `Refs: X12.2`, focusing on the CSS-injection guard, the contrast gate, caching and permissions.

---

## X12.3 — Shells for nothi and poth

**Goal.** The frames of all portals in nothi and poth match the mockups. Classic layouts stay as they are.

**In:**
1. **Poth officer layout** (mockup screens 1–3):
   - **Top bar** (charcoal, 58 px): DSCC seal and "ই-রিকশা · DSCC", the **modules** of `OFFICER_MENU` as top-level tabs with a yellow underline on the active one, and counts as yellow pills.
   - **Right side of the bar:** **command search** (Ctrl/⌘ K opens the existing `GlobalSearch` as a palette: pages, application numbers, registration numbers, people), notifications, and the user avatar (yellow) with the user menu and the style switch.
   - **Sub-header** (white): crumb, page title in the heading font, page actions on the right, and the module's pages as underline tabs. Each module's own menu items become these tabs, from the same menu config and permissions.
   - **Below 820 px:** the modules move into a slide-in drawer opened by ☰.
2. **Nothi officer layout** (nothi mockup):
   - dark ink rail, text-first, module headings, active item with a marigold left bar;
   - top bar with the Bangla calendar date and the English date, search, language and user;
   - a drawer below 900 px.
3. **Citizen layouts:**
   - **poth:** white top bar with the logo, pill navigation (active pill in charcoal), avatar; on phones a bottom tab bar with 5 items.
   - **nothi:** as its mockup.
4. **Field PWA, login, 403, 404, offline pages:** style colours and fonts; larger type in the field app.
5. **Footer:** the style switch (and the skin switch under classic only).
6. **Bangla calendar helper:** `formatBanglaCalendar(date)` for the revised Bangladesh calendar, used in the nothi top bar and the poth dashboard crumb. Test 14 April, 15 and 16 November, 10 December, and a leap year.

**Done when:** every page opens in each style's shell at 1440, 1024, 768 and 360 px with no horizontal scroll, and the menus show exactly the same items per role as classic (the RBAC menu tests run for all three styles).

**Tests:**
- Layout render per style.
- RBAC menu parity across styles.
- Command palette keyboard flow.
- Drawers (keyboard, focus trap).
- Calendar helper.
- `e2e-style` navigation for both styles.

---

## X12.4 — Nothi officer screens

**Goal.** The nothi structure from `system-ui-mockup.html`.

**In:**
1. **Dashboard:**
   - kicker (scope), greeting title, a lede sentence built from the KPIs;
   - **ledger strip** (`Ledger` replaces `KpiRow`, same data and drill-down);
   - "আমার টেবিল" (my desk) register: file no. in mono, applicant with zone/ward, service, step stamp, age (overdue in sindoor), and tabs All / Overdue / Today;
   - zone bars, a 14-day ink bar chart (today in sindoor) and the activity feed.
2. **Registers:**
   - the filter sentence (`FilterSentence`) on the vehicles, owners, drivers, garages, cases and licences pages, producing the same query params as the existing filter bar;
   - plates bordered, numbers in mono, "N দিন বাকি" (N days left).
3. **File view** (application and licence-application detail):
   - file head with file no., memo no. (or the file no. only plus a follow-up), meta line and the round status stamp "ধাপ n / m" (step n of m);
   - folder tabs mapped to existing sections, hidden when empty;
   - the left sheet with ruled key/value blocks and document thumbnails with "✓ যাচাই" (checked);
   - **নোটশিট** (note sheet) from the existing timeline and remarks;
   - the **সিদ্ধান্ত** (decision) box with exactly the actions the API allows, a remark field, and "স্বাক্ষর করে পাঠান" (sign and send) for forward or approve.
4. **Profiles and reports:** the same patterns; charts in ink, marigold and sindoor.

**Tests:**
- `Ledger` equals `KpiRow` data.
- The lede sentence in both languages, including zero and plural cases.
- `FilterSentence` query params equal the filter bar's.
- File view: tabs hidden when empty, the stamp step, the decision box action list from the API.
- `e2e-style STYLE=nothi`: process one application end to end.

---

## X12.5 — Poth officer screens ★

**Goal.** The poth structure from `poth-ui-mockup.html` (screens 1–3), the screens that set the system apart.

**In:**
1. **Dashboard:**
   - crumb (weekday and date), greeting, filter buttons on the right, sub-tabs আজ · পাইপলাইন · অঞ্চল · আদায় (today, pipeline, zones, collections) mapped to existing dashboard sections;
   - **StatRow:** 4 stats with a sparkline and a delta pill. The first, "আপনার কাজ" (your tasks), is filled with signal yellow. Same KPI data and drill-down as today;
   - **"আবেদনের পথ" (application path), the transit line:** the stations are the workflow steps of the selected service (from the pipeline API), the count above each station, and the average wait below. The station with the most waiting gets a yellow dot and a flag "সবচেয়ে বেশি জমে আছে" (most waiting here). Clicking a station opens the inbox filtered to that step. The service dropdown lists the services the user can see. **Vertical on phones;**
   - **"আপনার কাজ" (your tasks):** the officer's inbox top 5 with initials avatar, name, application no., zone, a service tag with the zone dot, and an age chip (red when overdue), plus a link to the inbox;
   - **"অঞ্চল লাইন" (zone lines):** one coloured line per zone (zone colour from data), registered/target %, and the field activity feed.
2. **Application inbox (split view)**, the new default list for applications under poth:
   - **left list** (380 px): title, chips (আমার, দেরি, আজ, সব — mine, overdue, today, all — with counts), search, items (name, age chip, number and zone, service tag, current step);
   - **right detail** for the selected item, without a page change; the URL keeps `?selected=<id>` so it can be shared and the browser back button works:
     - header: number, submitted, channel, name, tags, status;
     - a mini transit line of the steps;
     - two panels: owner, then vehicle and garage (full NID and mobile; verification marks);
     - document thumbnails with checked or needs-attention marks;
     - history;
     - a **sticky action bar** with a remark field and exactly the API's allowed actions. The primary is charcoal ("অনুমোদন করে পাঠান", approve and send), with return and reject. Keyboard: `A` approve/forward, `R` return, `J`/`K` next/previous, but not while typing in a field;
   - **below 1000 px:** list and detail stack; selecting opens the detail full-screen with a back button.

   The existing full detail page stays reachable ("পুরো পাতা খুলুন", open full page) for actions that need it.
3. **Registers:**
   - a facet column on the left with counts (zone, fitness, driver, dues, status, depending on the page; counts from the API, adding a light facet-count endpoint only if needed);
   - applied filters as chips above the table with ✕;
   - status tabs with counts in the sub-header;
   - column chooser and Excel export where export exists;
   - sticky table header, zone shown as a coloured station dot, fitness remaining as a small bar (red ≤ 7 days);
   - on phones, the facets become a "ফিল্টার" (filter) sheet.
4. **Profiles and reports:** panels with the dl/dt layout, alert banners, charts in charcoal with yellow for "now" and zone colours for zones (ECharts theme from tokens).

**Tests:**
- StatRow equals `KpiRow` data.
- Transit line: stations from the pipeline data, the busiest station, click → inbox filter, vertical layout on phones.
- Split inbox: selection in the URL, keyboard shortcuts (and not while typing), actions equal the API's, the remark required where it was required, mobile stacking.
- Facet counts and chips produce the same query as the existing filters.
- `e2e-style STYLE=poth`: process two applications from the inbox with the keyboard; filter a register by facets.

**Independent review (★):** `phase-reviewer` on `Refs: X12.5`, focusing on: no change in actions or permissions, keyboard safety, URL state, performance of the inbox with 500 items (virtualised list if needed).

---

## X12.6 — Citizen portal and homepage in nothi and poth

**In:**
1. **Citizen home:**
   - **poth:** greeting; the yellow **"এখন আপনার কাজ"** (what you must do now) card from the X9.4 next action (deadline at the top right, one charcoal button); the **journey** as a vertical line with stations (done charcoal, current yellow, pending hollow); a photo panel; small cards for my vehicle, fines and dues; "নতুন আবেদন" (new application) as four tiles with zone-style line circles.
   - **nothi:** ticket, route line, three-cell ledger and numbered services, as its mockup.
2. **Other citizen pages in both styles:** application detail (journey plus timeline plus the allowed actions), payments and fines, vehicles and licences, wizards (large touch targets), profile.
3. **Photo:** `docs/images/erickshaw.png` compressed to a WebP of about 150 KB (keep the transparency) in `frontend/src/assets/` and `homepage/assets/`. The 6 MB original is not bundled.
4. **Homepage** (`homepage/`, static):
   - `css/poth.css` and `css/nothi.css` next to the current stylesheet;
   - `config.js` gets `HOME_UI` from the public default and honours `?ui=`; published appearance overrides via `appearance.css`;
   - **poth:** charcoal hero, a headline with a yellow second line, the photo standing on a yellow block, a road-marking strip, and "আপনি কী করতে চান?" (what do you want to do?) as four large rows with line circles. Same pages and content as today.

**Tests:**
- Next-action card and journey per X9.4 state, in both styles.
- Homepage link and i18n checks per stylesheet.
- 360 px screenshots, no horizontal scroll.
- Citizen home under 1 MB on a phone profile.

---

## X12.7 — All styles end to end, print, docs, audit

**In:**
- the full e2e suite under each style: `make e2e`, `make e2e-style STYLE=nothi FULL=1`, `make e2e-style STYLE=poth FULL=1`, fixing every failure (selectors by role and label, not classic classes);
- print stylesheets: the file view, receipts screen, registers;
- an Appearance editor round trip in e2e;
- docs (§0.6) with screenshots of the same three screens in all three styles;
- `DEPLOY.md`: how to set the default on the VM, and that `appearance.css` must not be cached by the front proxy for longer than its ETag allows.

**Then:** `/phase-done X12` and `/audit-phase X12`; deploy to the VM; demonstrate with `?ui=poth`, or set the default in Master settings.

**Done when:**
- All three style suites are green twice in a row, and `make ci` is green.
- The admin can choose the default, allow or deny user switching, and recolour any style with the contrast gate.

**Manual test (the human):**
- Show the three looks to two colleagues who know none of them; note which looks most like a professional product.
- Recolour poth's primary to DSCC's red in the editor, publish, check a phone, then restore.
- Process an application with the keyboard in the poth inbox.
