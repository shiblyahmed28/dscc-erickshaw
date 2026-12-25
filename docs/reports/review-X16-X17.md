# Independent review of X16 and X17

2026-12-25, on `abe47cf` (tag `final-reviewed`). Two fresh `phase-reviewer` agents read the prompts, the commits (`ef60d9e`, `87b68e8`; `d65ab4c`) and the code as it is now. They ran no tests. Every high and medium finding was checked in the code before anything was changed: all ten were right. This closes I-09 of the final review.

| Sub-phase | High | Medium | Low | State |
| --- | --- | --- | --- | --- |
| X16 chassis protection switches | 0 | 5 | 11 | high and medium fixed |
| X17 owner photo on the card | 1 | 4 | 9 | high and medium fixed |

## Fixed

| Id | Was wrong | Now | Test |
| --- | --- | --- | --- |
| X17-H1 | After a transfer the new owner could download the **old owner's** card (photo, full NID, address), if DSCC had switched on card downloads for citizens (off by default) | Only a card printed for the present owner is offered (`fleet.selectors.owners_card`) | `test_x17_card_photo.py` |
| X17-M1 | A draft that named somebody else's file id had that picture rewritten, and its original deleted, before the file was refused; the staff routes had the same gap | A file is changed only if it is an application document that no other application uses (`steps.may_attach`); a person's paper is never attached to another person | same |
| X17-M2 | A readable but **wrong** photo on an issued card could not be corrected | A verified photo given after the registration comes first; a super admin has "Replace owner photo" beside the free re-print | same |
| X17-M3 | A licence renewal printed the old photo; a damaged newest photo stopped the licence PDF although an older one was good | The renewal's photo is copied; an unreadable one is passed over | same |
| X17-M4 | A licence or driver card was made with an empty photo box when the file store did not answer | An error, and the licence task tries again | same |
| X16-M1 | The manufacturer's bulk import asked for part numbers, plate photo and quota also with those switches off | The import follows the switches | `test_x16_policy.py` |
| X16-M2 | A citizen's chassis check made while the sale code was off stayed good after it was switched on again | Such a check ends; the code is asked | same |
| X16-M3 | The inspector could not fail a vehicle because its **typed** chassis number differs | A matches / differs question for a typed chassis, whatever the switches say; "differs" fails the inspection with that reason | `test_x16_switches.py` |
| X16-M4 | With the chip switch off, a chip that was tapped at a plate check was silently ignored, and the inspection page offered no tap | A tapped chip is always read; the inspection offers it as optional | `test_plates.py`, `test_x16_switches.py` |
| X16-M5 | Counter staff saw "no approved chassis found" for a chassis that exists but is not approved, or whose maker's licence ended, and could be led into the typed form | The exact number is listed with the reason; the typed form names the reason; it is offered when no **exact** number is found (also X16-L6) | `test_x16_policy.py`, `test_x16_unknown_chassis.py` |

Two older tests expected an empty search for a chassis that is not approved. They now expect the reason (X16 prompt 3.4); it can still not be picked.

## Low findings, not changed

They are listed in `TODO.md` §3, "Review of X16 and X17".

## Checks after the fixes

- `make ci` green in one run: backend 5337 passed, 31 skipped, 94 %; frontend 1209 passed; build.
- Full browser suite (classic look): 122 passed, 1 skipped, 1 failed. The failure was the test's own time limit: at most 20 notification e-mails leave in a minute, and the test before it had used them, so the mail came after 93 seconds (limit 90). It waits up to 5 minutes now, with the same checks; it passed right after the same busy test.

## Not checked

No screen, print or phone was looked at in this review. The manual tests of both sub-phases stay with the human.
