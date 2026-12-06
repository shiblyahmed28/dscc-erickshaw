# Review XR-5 — H1 (public homepage, the `/erickshaw/` prefix)

Reviewed 2026-12-07 (Sonnet 5.5). One read-only `subphase-auditor`; every finding was checked against the code or the running stack
before acting. Checks: `make homepage-check`, `make nginx-test` (was red), `make hygiene`, vitest `licenceApps` (8 passed), Playwright
`homepage.spec.ts` + `two-ports.spec.ts` (16 passed), eslint/tsc/prettier on the touched frontend files.

| Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H1 | 34 | 22 | 6 | 2 | 4 | 8 | 3 | PASS WITH FIXES |

## Found and fixed
1. **High (Done-when 3) — the `kind` of a card was ignored.** `/citizen/apply?kind=…` opens the X3.2 chooser, which never read `kind`: the visitor landed on the chooser, not the chosen application, and the gap was not recorded. `ApplyChooserPage` now sends `kind=erickshaw` to `/apply/erickshaw` and only **marks** the licence card for `driving`/`garage`/`manufacturer` (a link must never create a licence application and its invoice). The return-to after login already kept the query string. *Tests:* two vitest cases in `licenceApps.test.tsx`.
2. **Medium — the track card pointed to `apply?kind=track`.** Now `…/citizen/applications`, with its own button text (`services.track_open`, bn + en). *Test:* `homepage.spec.ts` asserts the href.
3. **Medium — `make nginx-test` was broken** (the configs include `homepage_headers.conf`, which the script did not mount). Fixed for dev and prod.
4. **Medium — the default of `HOME_APPLY_URL_TEMPLATE` was mangled** in `10-homepage-config.sh` when the variable was unset (`${V:=…{kind}}` closes at the first `}`): the value became `\{citizen`. Set by hand now.
5. **Medium — no config-generation test.** `infra/nginx/test.sh` (so `make nginx-test`) now renders the template with variables set and with none set and checks every value (this test is what found item 4).
6. **Medium — an unknown `/pages/…` URL showed nginx's bare 404**, not the homepage's own `404.html`; the e2e test checked only the status. `error_page 404 /pages/404.html` in dev and prod; the test now checks the page.
7. **High (prod build) — `VITE_API_BASE` was hard-coded `/api/v1`**, so a prefixed build would call `https://spectrumbd.net/api/v1` outside the prefix. Now `${PUBLIC_BASE_PATH:-}/api/v1` (empty prefix = unchanged). Not built here: a production build was not run.
8. **Medium — `docs/DEPLOY_SPECTRUMBD.md` lied about its Blockers** ("None", while item 1 said the Vite base "must be made configurable" — it already is — and items 3–4 demanded `FORCE_SCRIPT_NAME` and a cookie `Path` the backend does not have and does not need behind a stripping proxy). §4 rewritten with six honest items (Keycloak under the prefix unproven; client redirect URIs and `PUBLIC_BASE_URL` must carry the prefix; the `HOME_*` defaults would double it; MinIO public URL; the dev simulation proves the homepage only); table rows 10, 16 and 19 corrected.

## Environment finding (not code)
The running nginx container had an **empty `/usr/share/nginx/homepage`** (a bind mount made before the folder was replaced by git operations): `/` answered 404. `docker compose up -d --force-recreate nginx` fixed it. After a branch switch or checkout that replaces `homepage/`, recreate nginx.

## Checked and found sound
No third-party host, CDN or Google Fonts (grep, e2e collector); fonts local; Bangla default; `localStorage` inside try/catch; relative links; the four cards' `kind` values; officer link from `HOME_OFFICER_URL`; no phone, address or fee in HTML (all in `content/*.json`); `fees.json` matches `REVISION_X.md` §5 for the listed codes; the CSP and the headers reach every homepage location and **not** the portals (a tested earlier regression); gzip, cache headers; the old `/` → `/citizen/` redirect is gone; link checker wired into `make ci`; no secrets in `homepage/`; the Django prefix settings are env-driven (`ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `OFFICER_BASE_URL`, `CITIZEN_BASE_URL`).

## Deferred (TODO Follow-ups)
- No Noto Sans Bengali **Medium** weight (the prompt asks for Regular, Medium, Bold); low.
- The 404 page uses inline `style=` attributes, which the homepage CSP (`style-src 'self'`) blocks: cosmetic. Move them to `site.css`.
- A prefixed production build and one login under `/erickshaw/` have **not** been run (DEPLOY_SPECTRUMBD §4 items 1–3): a manual test for the human before the VM.
- `fees.json` registration (8,000/10,000) and fitness (1,000) amounts not checked against `docs/legal/`.
