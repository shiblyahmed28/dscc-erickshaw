---
description: DSCC Officer app — where are we and what is the exact next command (read-only)
---

# Where are we? (read-only)

Do not change any file. Do not run builds.

1. Read `mobileapp/STATUS.md` and `mobileapp/TODO.md`.
2. Run `git status --short` and `git log --oneline -5`.
3. Answer in at most 10 lines:
   - Last completed sub-phase and its commit.
   - Anything in progress (`[~]` in TODO.md, or uncommitted changes).
   - Sub-phases built but not yet checked by `/m-check` (TODO "checked by" is `–`).
   - Phase whose sub-phases are all done but which has no audit yet.
   - **The exact next command**, one of: `/m-subphase <ID>`, `/m-check <ID>`, `/m-audit M<n>`.
