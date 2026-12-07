---
description: Mobile app — where are we and the exact next command (read-only)
---

# Where is the mobile app? (read-only)

Do not change any file and do not build.

1. Read `mobileapp/STATUS.md` and `mobileapp/TODO.md`.
2. Run `git status --short` and `git log --oneline -5`.
3. Answer in at most 10 lines:
   - the last completed sub-phase and its commit;
   - anything in progress (`[~]` or uncommitted changes);
   - sub-phases built but not yet checked by `/m-check` (TODO line "checked by" is `–`);
   - a phase whose sub-phases are all done but has no audit;
   - 📱 items waiting for the human;
   - **the exact next command** (`/m-subphase <ID>`, `/m-check <ID>` or `/m-audit M<n>`) and **the model** for it from `mobileapp/INSTRUCTIONS.md` §2.
