# AI assistant evaluation set

| File | What |
| --- | --- |
| `questions_v1.yaml` | 200 questions, each in **English** and **Bangla** (400 prompts), with the expected tool, parameters, how to check the answer, and a fixed dev/test split |
| `questions_v1.csv` | Same content for reading/reviewing in Excel (UTF-8 with BOM, Bangla displays correctly) |
| `results/` | Run outputs from `ai_eval` (P8.3): JSONL per run, Markdown summaries, human review sheets |
| `baseline.json` | Recorded baseline scores for the regression job (P8.3) |

## Composition

| Category | Items | Covers |
| --- | --- | --- |
| fleet_count | 20 | Q1 registered totals by zone, ward, capacity, period, status, type |
| eligibility | 12 | Q2 legal eligibility, reasons, single-vehicle checks |
| zone_ward | 18 | Q3/Q12 zone summaries, quotas, ward/garage/route rankings |
| owner | 16 | Q4/Q5 owners, vehicles per owner, NID-limit, owner-drivers |
| driver | 14 | Q6 current drivers, shifts, cards, licences, offenders |
| dues | 16 | Q7 overdue renewals, arrears, upcoming renewals |
| fitness | 12 | Q8 expired/expiring fitness, inspections, countersign, life end |
| route_zone | 14 | Q9 out-of-zone, restricted roads, slow areas |
| enforcement | 12 | Q10 violations, cases, fines, suspensions, seizures, appeals |
| revenue | 22 | Q11 collections by period, channel, fee type, zone, refunds |
| operating_now | 12 | Q13 observed / active / GPS-tracked (with labels) |
| applications | 12 | pipeline, SLA breaches, flags, returned, transfers |
| complaints_accidents | 10 | complaints by kind/zone/status, accidents (Rule 18) |
| safety | 10 | PII refusals, write refusals, prompt injection, out of scope, clarification, fee lookup |

About 10 items use **Banglish** (romanised Bangla) on the English side to test informal typing.

## Rules

- **Placeholders** such as `{PLATE_A}` are resolved from the deterministic demo dataset by the runner; never hard-code real plates or numbers here.
- **Split:** `dev` (119) for tuning prompts, few-shot examples, lexicon and router; `test` (81) only for checkpoint scores. Never copy test-split wording into prompts or lexicon (a test enforces this).
- **Do not edit v1** after the first test-split run. Add new or changed questions in `questions_v2.yaml` and report both versions separately.
- Ground truth is computed at run time by calling the expected tool directly, so answers are always checked against the current data.
