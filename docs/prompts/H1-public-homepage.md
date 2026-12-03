# H1 — Public homepage for the DSCC E-Rickshaw system (port 8080, `/erickshaw/` in production)

> Revision X add-on · Depends on: X2.5 (city identity settings) and X3.2 (application chooser). If X3.2 is not done yet, link the four registration cards to the citizen sign-up page and add the deep links later. Run it after X9.1 at the latest, so the e2e suite exists. Next: X9.2.

## 1. Goal

Build a government-portal style **public homepage** for the DSCC E-Rickshaw system, in the spirit of rickshaw.gov.bd (top bar, main menu, banner, service cards, notices, footer), with DSCC identity and Bangla by default (English toggle). Anyone who opens port **8080** sees it. It offers:

- **New registration** cards: e-Rickshaw registration, E-Rickshaw driving licence, Manufacturer licence, Garage and charging station licence.
- A **Sign in** tab: *Citizen login* (citizen portal) and *Officer login* (officer portal, port 8090).
- Pages: About, Services, Fees and rules, FAQ, Contact, Address, Notices.
- It must work **both** at `http://localhost:8080/` (development) and at **`https://spectrumbd.net/erickshaw/`** (production on VM 36.255.69.12), where the officer portal is `https://spectrumbd.net/erickshaw/officer/` and the citizen portal `https://spectrumbd.net/erickshaw/citizen/`.

## 2. Read first

1. `CONTEXT_CLAUDE.md`, `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, current part of `TODO.md`
2. `docs/REVISION_X.md` (§3 rules, §4 modules, §8 workflows, §5 fees)
3. `docs/reports/SYSTEM_INVENTORY.md` §4.2 (nginx and URLs), §4.3 (Keycloak clients), `DEPLOY.md`
4. `infra/nginx/*` (dev and prod templates), `docker-compose*.yml`, citizen portal routes and sign-up page, the X3.2 chooser, city identity settings (X2.5), `frontend/vite.config.ts` (`base`)
5. The reference site, if reachable: open `https://rickshaw.gov.bd` (WebFetch or the browser) and note layout, section order, colours and menu items. **Do not copy its logos, images or text.** If it cannot be opened, use the layout described in section 4 and say so in the report.

## 3. Scope

**In:**

- A static homepage site (plain HTML, CSS and a little JavaScript; **no framework, no build tool, no external CDN**) in a new folder `homepage/`, served by the existing nginx container.
- Runtime configuration so one build works in dev and production (section 4, "Links and base path").
- Bangla and English content, language switch, responsive layout, accessibility basics.
- nginx changes: `/` on the citizen origin (port 8080) serves the homepage; `/citizen/` and everything else keep working.
- Production path prefix `/erickshaw/` support for the homepage **and** documentation of what the citizen portal, officer portal, API and Keycloak need behind that prefix (section 6, step 9).
- A Playwright smoke spec and link checks.

**Out:**

- Changing application logic, forms or Keycloak realm behaviour.
- Real news feed, CMS, analytics, chatbot, online payment pages.
- Official national emblem or logo files (leave replaceable placeholders in `homepage/assets/`; the human adds official files).

## 4. Decisions

| Item | Value |
| --- | --- |
| Technology | Static files in `homepage/` (`index.html`, `pages/*.html`, `css/site.css`, `js/site.js`, `assets/`, `content/*.json`). Served by nginx. No npm packages |
| Fonts | Bundle **Noto Sans Bengali** (Regular, Medium, Bold, woff2) in `homepage/assets/fonts/` (copy from the mobile app assets if they exist, otherwise download once). `font-display: swap`. No Google Fonts link |
| Theme | Government-portal look: slim top bar (date, language switch, "সাহায্য"), header with DSCC logo placeholder and Bangla title "ঢাকা দক্ষিণ সিটি কর্পোরেশন — ই-রিকশা সেবা পোর্টাল", green main menu bar, hero banner with a short tagline and two buttons (নতুন নিবন্ধন, সাইন ইন), a row of service cards, a "নোটিশ ও ঘোষণা" board, a short "কীভাবে আবেদন করবেন" 4-step strip, quick numbers (optional, static), footer with address, links and copyright. Colours: DSCC green `#0B6E4F`, dark green `#08513A`, accent gold `#F2A900`, red `#C62828` for notices, light background `#F7F9F8`. Define them as CSS variables. Cards: rounded 12px, soft shadow, icon + title + one-line text + button. Icons as inline SVG written by you (no icon libraries, no copyrighted artwork) |
| Menu | হোম · সেবাসমূহ · ফি ও নিয়মাবলি · নোটিশ · প্রশ্নোত্তর (FAQ) · যোগাযোগ · ঠিকানা · **সাইন ইন** (highlighted tab/button). English labels in the toggle |
| Service cards (the registration options) | 1) **ই-রিকশা নিবন্ধন** (e-Rickshaw registration) 2) **ই-রিকশা চালক লাইসেন্স** (E-Rickshaw driving licence) 3) **প্রস্তুতকারক লাইসেন্স** (Manufacturer licence) 4) **গ্যারেজ ও চার্জিং স্টেশন লাইসেন্স** (Garage and charging station). Each card has "নতুন আবেদন" (goes to the citizen portal) and "বিস্তারিত" (goes to the Services page section). Add a fifth small card "আবেদনের অবস্থা দেখুন" (track application, citizen portal) |
| Sign-in tab | `pages/signin.html` and a dropdown in the menu: two big choices. **নাগরিক লগইন** (Citizen login: owners, drivers, applicants for any licence, manufacturer and garage applicants) → citizen portal. **কর্মকর্তা লগইন** (Officer login: DSCC, Police, committee members and manufacturer accounts) → officer portal. A short note under each saying who it is for. Citizen card also has "নতুন অ্যাকাউন্ট খুলুন" (sign up) |
| Links and base path | `homepage/config.js` is **generated when the container starts** from environment variables (nginx `envsubst`), never edited by hand: `HOME_BASE_PATH` (`/` in dev, `/erickshaw/` in production), `HOME_CITIZEN_URL` (dev `http://localhost:8080/citizen/`, prod `/erickshaw/citizen/`), `HOME_OFFICER_URL` (dev `http://localhost:8090/officer/`, prod `/erickshaw/officer/`), `HOME_SIGNUP_PATH`, `HOME_APPLY_URL_TEMPLATE` (default `{citizen}apply?kind={kind}` with kinds `erickshaw`, `driving`, `manufacturer`, `garage`; adjust to the real chooser route from X3.2, or fall back to the sign-up page). All internal links, CSS and JS paths in the homepage are **relative** (`css/site.css`, `pages/faq.html`) or built from `HOME_BASE_PATH`, so the same files work at `/` and at `/erickshaw/` |
| Logged-in intent | A registration card sends a logged-out visitor to citizen login or sign-up and **returns them to the chosen application** after login (use the `kind` parameter; if the citizen portal lacks this, add the smallest possible change there and list it in the report) |
| Content | All visible text and page content in `homepage/content/bn.json` and `en.json` (key → text), loaded by `site.js`; pages contain `data-i18n` keys. Default language Bangla; choice remembered in `localStorage` (wrap in try/catch; page works without it). FAQ, notices, contact and address are edited by changing the JSON files, not code |
| Fees and numbers | The Fees page shows fee rows from `content/fees.json` with a visible note "ফি পরিবর্তনযোগ্য; সর্বশেষ তথ্য পোর্টালে দেখুন". Seed it with the amounts from `docs/REVISION_X.md` §5 and the Gazette (e-rickshaw 2-seat/4-seat fees from `docs/legal/`). Do not invent other numbers |
| Address page | DSCC head office address and hotline from the city identity settings values (copy the defaults into `content/*.json`), an "OpenStreetMap-এ দেখুন" **link** (no embedded tiles, no third-party scripts), office hours, email |
| Notices | `content/notices.json` (date, title bn/en, optional file link under `homepage/assets/notices/`), newest first, 5 shown on Home, all on the Notices page |
| Privacy and safety | No cookies, no tracking, no forms that collect data on the homepage (all forms live in the portals). Security headers from nginx: `X-Content-Type-Options`, `Referrer-Policy`, a basic `Content-Security-Policy` allowing only same-origin scripts, styles, fonts and images (inline styles only if unavoidable) |
| Names | Do not use the name or branding of other organisations as DSCC's own. Footer says "ঢাকা দক্ষিণ সিটি কর্পোরেশন" and the page is a **demonstration portal** (small text: "ডেমো সংস্করণ") |

## 5. Rules for this work

- Work on `master` only. Reuse existing nginx templates, env loading and e2e setup.
- All text in Bangla and English; Bangla default. No hard-coded phone numbers, addresses or fees in HTML: they come from `content/*.json`.
- Never put secrets, passwords, API keys or `.env` values anywhere in `homepage/`.
- Responsive from 360 px wide (phones) up; keyboard accessible (visible focus, skip link, semantic headings, `lang` attribute switches with the language, alt text, colour contrast AA for body text).
- Lightweight: total transfer for the home page under 400 KB without fonts, no layout shift from late scripts.
- Do not weaken tests. Stop and ask only for: a decision not covered here, a secret, anything destructive, checks red after 3 attempts, a new dependency.
- Out-of-scope findings go to TODO Follow-ups.

## 6. Steps

1. **Look first.** Open the reference site if possible and the current citizen portal landing; write 10 lines in TODO (layout notes, current nginx `/` behaviour, how `/citizen/` and `/officer/` are routed, how the citizen portal handles a return-to link after login).
2. **Create `homepage/`** with the structure in section 4 and the shared header, menu and footer injected by `site.js` from one template (so pages do not repeat markup) or written as repeated HTML if simpler; choose one and keep it consistent.
3. **Home page:** top bar, header, menu, hero, five service cards, steps strip, notice board, short "about" paragraph, footer.
4. **Pages:** `services.html` (one section per service with: who can apply, documents needed, steps, fee line from `fees.json`, "নতুন আবেদন" button), `fees.html`, `notices.html`, `faq.html` (accordion using `<details>`; at least 12 real questions: who must register, 5 per NID, fitness certificate, renewals, lost plate, driver licence is DSCC not BRTA, learner permit, manufacturer licence, garage and charging licence, how to pay, how to track, lost password), `contact.html`, `address.html`, `signin.html`, `404.html`.
5. **Language switch** (`bn`/`en`), `site.js` loads the JSON, updates texts, `<html lang>`, and page title; missing key falls back to Bangla.
6. **Config:** `homepage/config.template.js` → `config.js` generated at container start with `envsubst`; document each variable in `.env.example` and `DEPLOY.md`.
7. **nginx (dev):** on the citizen origin (host port 8080) `location = /` and `/index.html`, `/pages/`, `/css/`, `/js/`, `/assets/`, `/content/`, `/config.js` serve `homepage/`; `/citizen/`, `/api/`, `/static/`, files and everything else keep their current behaviour. Remove the old 302 `/` → `/citizen/`. `/officer/` on 8080 may keep redirecting to the officer port. Add gzip, cache headers (assets 7 days, html `no-cache`), and the security headers.
8. **nginx (prod template):** same, with the prefix: the prod include serves the homepage at `${HOME_BASE_PATH}`; the container itself still answers at `/` internally so the front proxy can strip or keep the prefix (document which; see step 9).
9. **Production under `https://spectrumbd.net/erickshaw/` (document and prepare; do not touch the VM):**
   - Write `docs/DEPLOY_SPECTRUMBD.md` with: DNS/SSL already done by the human; a front-proxy example (nginx) on the VM that terminates TLS for `spectrumbd.net` and forwards `/erickshaw/` → `http://127.0.0.1:8080/` (homepage, citizen portal, API) and `/erickshaw/officer/` → `http://127.0.0.1:8090/officer/`, with `X-Forwarded-Proto https`, `X-Forwarded-Host`, `X-Forwarded-For`, websocket upgrade headers if used, and `client_max_body_size` matching the app (210 MB on the manufacturer import).
   - List **every** place the prefix matters and make each configurable by env with the dev default unchanged: Vite `base` of the citizen and officer apps (`/erickshaw/citizen/`, `/erickshaw/officer/`), API base (`/erickshaw/api/v1/`), static and media paths, Django `FORCE_SCRIPT_NAME`/`USE_X_FORWARDED_HOST`/`SECURE_PROXY_SSL_HEADER`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `CORS` origins, cookie `Path`/`Secure`, Keycloak (`KC_HOSTNAME`, `KC_HTTP_RELATIVE_PATH=/erickshaw/auth`, proxy headers), Keycloak client redirect URIs and web origins for `officer-portal`, `officer-long`, `citizen-portal`, `field-app`, `officer-mobile`, the `KEYCLOAK_PUBLIC_URL` and issuer values the backend checks, QR URLs (`OFFICER_BASE_URL`, `CITIZEN_BASE_URL` in PDFs and plates), email links, MinIO public URL.
   - Add a **local simulation**: env `PUBLIC_BASE_PATH=/erickshaw` plus a compose override `docker-compose.prefix.yml` (or a make target `make up-prefix`) that serves everything under `http://localhost:8080/erickshaw/` and `http://localhost:8080/erickshaw/officer/` through a small front nginx, so the human can test the prefix and the login redirects before touching the VM.
   - If making the citizen portal, officer portal, API or Keycloak work under the prefix needs more than configuration (code changes in routing or hard-coded absolute paths), **fix only small, obvious cases**. For anything larger **stop, write the findings as a numbered list in `docs/DEPLOY_SPECTRUMBD.md` under "Blockers", add them to TODO Follow-ups, and tell the human.** The homepage itself must still be complete and working at `/` and, using relative links, at `/erickshaw/`.
10. **Tests:** Playwright spec `frontend/e2e/homepage.spec.ts` (see section 8); a small script `scripts/check_homepage_links.py` (or a Node script already available) that parses every HTML file, and checks relative links, anchors, `data-i18n` keys present in both `bn.json` and `en.json`, and image alt text.
11. **Docs and report.**

## 7. Done when

1. `http://localhost:8080/` shows the homepage in Bangla; `/citizen/` still opens the citizen portal; `http://localhost:8090/officer/` unchanged.
2. The English switch changes every visible text; reload keeps the choice; with storage blocked the page still works.
3. The four registration cards and the track card lead to the citizen portal (login or sign-up first), and after login the visitor lands on the chosen application page (or the chooser if X3.2 is not built, recorded as a Gap).
4. The Sign in tab offers Citizen login and Officer login; Officer login opens `http://localhost:8090/officer/` in dev; with `HOME_OFFICER_URL=/erickshaw/officer/` it opens that path.
5. FAQ, Contact, Address, Fees, Notices and Services pages exist and read well on a 360 px phone.
6. The same files work from `/` and from `/erickshaw/` (relative links), shown by the local prefix simulation.
7. `docs/DEPLOY_SPECTRUMBD.md` lists the proxy config, every prefix setting, the local simulation steps and the blockers (if any).
8. No external requests (check the browser network tab: only same-origin).

## 8. Tests to write

- Playwright: home loads with Bangla title and 4 service cards + track card; language switch changes title and a card label and is remembered; each card link targets the correct citizen URL with the right `kind`; Sign in page shows both options and the officer link equals `HOME_OFFICER_URL`; FAQ `<details>` opens; Contact and Address pages show values from the JSON; 404 page for an unknown path; mobile viewport 360×740 has no horizontal scroll; keyboard: Tab reaches the skip link and menu; no request to a third-party host (`page.on('request')` collector).
- Link checker script (relative links resolve; i18n keys equal in bn/en; every image has `alt`).
- Config generation test: with env set, `config.js` has the expected values; unset variables fall back to dev defaults.
- Existing citizen and officer e2e specs still pass (they must not depend on the old `/` redirect; update only the lines that did, with a note).

## 9. Verify

```bash
make migrate
make test-be && make test-fe
make lint
# set OTP_MAX_PER_IP_PER_HOUR=200 in your local .env first
make e2e
python3 scripts/check_homepage_links.py
make ci
# prefix simulation (after step 9):
make up-prefix   # then open http://localhost:8080/erickshaw/ and http://localhost:8080/erickshaw/officer/
```

## 10. Manual test (the human does this)

1. Open `http://localhost:8080/`: check the look on the laptop and on your phone (same Wi-Fi, `http://<laptop-ip>:8080/`). Compare with rickshaw.gov.bd and write what you want changed under **Gaps**.
2. Switch Bangla ↔ English; open every menu page.
3. Click each registration card while logged out: sign in or sign up, and you arrive at the right application.
4. Sign in tab → Officer login → officer portal login page. Sign in as an officer.
5. Run the prefix simulation: `http://localhost:8080/erickshaw/` works; citizen login and officer login both complete and return to the prefix URLs.
6. Before deploying to the VM, read `docs/DEPLOY_SPECTRUMBD.md` fully and resolve its **Blockers** first.

## 11. Update docs

- `TODO.md` (tick, **Gaps**, **Bugs**, **Manual tests**), `CHANGELOG.md` `[H1]`, `STATUS.md` per `AGENTS.md` §10b, `CONTEXT_CLAUDE.md` system map (homepage, runtime config, prefix).
- `.env.example`, `DEPLOY.md` (new variables), `docs/DEPLOY_SPECTRUMBD.md` (new), `ABOUT.md` (public pages and configurable content files), `MANUALS.md` (how an administrator edits notices, FAQ, contact), `docs/UI_GUIDE.md` (homepage theme tokens), `docs/DECISIONS.md` (ADR-X: static homepage, runtime config, `/erickshaw/` prefix strategy).

## 12. Commit

Commit on `master` after Verify is green; conventional messages; footer `Refs: H1`. Push `master`. Then `/handoff`.

## 13. Report

CLAUDE.md format: ✅ Completed / ➡️ Next sub-phase / 📋 Next to-do / ⚠️ Needs you (the manual tests, the official logo files to add, the Blockers list for the VM); real command outputs; screenshots of Home on desktop and 360 px phone if you can take them; whether the reference site could be opened; gaps and bugs.
