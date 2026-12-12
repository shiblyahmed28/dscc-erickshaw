# What is in this pack (12 December)

Unzip at the repository root. Nothing existing is overwritten except `docs/prompts/NEXT_ORDER.md`.

| File | What |
| --- | --- |
| `docs/prompts/X16-chassis-protection-switches.md` | chassis protection tick boxes, existence-only check, unknown chassis with flag |
| `docs/prompts/X17-registration-card-owner-photo.md` | bug fix: owner photo on the card, photo normalising |
| `docs/prompts/RD1.1 … RD1.5` | DSCC Ride server, officer web pages, homepage fare box |
| `rideapp/` | the new DSCC Ride Flutter app: AGENTS, README, STATUS, TODO, spec, mockup, prompts RD2.1–RD2.6 |
| `.claude/commands/r-*.md` | `/r-where`, `/r-subphase`, `/r-check`, `/r-audit` for the ride app |
| `docs/prompts/NEXT_ORDER.md` | the new order: finish X12, X13, X14 first, then X17 → X16 → RD |

Before the first ride prompt, add one line to the root `CONTEXT_CLAUDE.md`: "DSCC Ride (hire app) is specified in `rideapp/docs/RIDE_SPEC.md`."
