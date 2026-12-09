# Changelog — mobile app

One entry per sub-phase: `[M1.2] YYYY-MM-DD`, then Added / Changed / Fixed / Gaps.

## [M0.1] 2026-12-09
- **Added:** the Flutter project `dscc_erickshaw` (Android, application id `bd.gov.dscc.erickshaw`, label "DSCC ই-রিকশা"), the allowed packages, the folder tree of `STRUCTURE.md`, the green start screen with its widget tests, and `make mobile-get / mobile-check / mobile-run / mobile-apk-debug / mobile-devices / mobile-reverse / mobile-logs`.
- **Changed:** Material widgets come from `material_ui` (ADR-M11).
- **Fixed:** nothing.
- **Gaps:** see `TODO.md` M0.1; the phone check (M0.1-6) waits for the human.

## [pack-3] 2026-12-07
- One app for citizens and officers, built with Claude Code; 16 prompts M0.1–M6.1; UI mockup `docs/mockups/mobile-app-mockup.html`; `LOCAL_TEST_MANUAL.md`; commands `/m-where`, `/m-subphase`, `/m-check`, `/m-audit`. Replaces the earlier officer-only packs.
