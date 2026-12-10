# X15 — Local open-source AI model for the officer assistant (optional, CPU only)

> Revision X · Phase X15 (3 sub-phases), **optional** · Depends on: **X14** (the assistant limits). Can run any time after X14. Officers only; the citizen assistant stays rule-based.

| ID | Title | Model | Review |
| --- | --- | --- | --- |
| X15.1 | Inference service: llama.cpp server in its own container (`--profile ai`), model bake-off on the 8-core / 32 GB machine | Sonnet 5.5 | self |
| X15.2 | Officer AI engine: natural-language questions answered through **read-only tools** over the existing selectors, with RBAC, zones, citations and audit | **Opus 5.5** | ★ independent session |
| X15.3 | Evaluation, safety and production sizing (12-core / 64 GB) | Sonnet 5.5 | `/audit-phase X15` |

## 0. Shared part

### 0.1 What and why

Officers ask in plain Bangla or English, and the assistant answers using the live data they are allowed to see. It can follow relationships, for example:
- "রহিমা বেগমের নামে কয়টি গাড়ি, কোনটির ফিটনেস শেষ?" (how many vehicles are in Rahima Begum's name, and which has expired fitness?);
- "who drives Dhaka South-E 12-3456 and does he have unpaid fines?";
- "which garages in zone 3 are full?";
- "show applications waiting more than 5 days in my zone".

It runs on DSCC's own server **without a GPU** and without sending data outside.

### 0.2 Model choice (verify again when you start; the field changes monthly)

CPU speed is limited by **memory bandwidth**, so **Mixture-of-Experts (MoE)** models that activate only about 3–5 B parameters per token are the best fit for these machines.

| Candidate | Why | Approx. size (4-bit GGUF) | Machine |
| --- | --- | --- | --- |
| **Gemma 4 26B A4B** (Apache 2.0) | ~4 B active of 26 B; strong multilingual, so Bangla matters; reported **~11.5 tokens/s CPU-only** on a 6P+4E mini PC with 64 GB DDR5 | ~15–17 GB | primary pick; fits the 32 GB test box (tight next to the stack, 8–16 K context) and comfortable on 64 GB |
| **Qwen 3.6 35B A3B** (Apache 2.0) | ~3–5 B active; strong at tool use and reasoning | ~22–23 GB | 64 GB production box |
| **gpt-oss-20b** (Apache 2.0) | ~3.6 B active; good tool calling; smaller | ~13 GB | fallback; check its Bangla in the bake-off |

All are larger and smarter than Qwen3-8B/9B class dense models, yet cost about a 4 B model per token on CPU. The **bake-off in X15.1 decides** on DSCC's real data and Bangla questions. Never choose by blog benchmarks alone.

### 0.3 Architecture (decided)

```
officer widget ─▶ /api/v1/assistant/officer/message/ (X14)
                    │  engine = rule (default) | llm  (setting ASSISTANT_OFFICER_ENGINE)
                    ▼
              LlmEngine (backend) ── tool calls ──▶ read-only tools (Python, existing selectors,
                    │                                RBAC + zones of THIS officer, audit)
                    ▼
              llm service (container "llm", llama.cpp server, OpenAI-compatible API,
                           internal network only, no internet, profile "ai")
```

- **The model never gets database access and never writes SQL.** It may only call **tools** that we write. Each tool:
  - is read-only;
  - has validated arguments and a row limit;
  - runs the same selectors and permission checks as the portal for the asking officer;
  - returns compact JSON with ids, so answers can link to records.
- **Tools** (first set):
  - `find_vehicle(reg_no|chassis)`, `find_person(nid|mobile|name)`, `get_person_overview(id)` (vehicles, licences, cases, dues);
  - `get_vehicle_overview(id)` (owner, driver, garage, fitness, dues, cases), `find_application(no)`, `list_applications(filters)`, `list_cases(filters)`, `list_garages(filters)`;
  - `count(entity, filters)` (aggregates within the officer's scope), `my_tasks()`, `explain_rule(topic)` (from the FAQ and BUSINESS_RULES);
  - all with zone scope and `limit ≤ 50`.
- **Answers:** in the question's language; short; every fact from a tool result, with links ("[প্রোফাইল]"). "I don't know" when the tools return nothing. No guessing of NIDs, amounts or dates.
- **Fallback:** if the model is down, slow (> `ASSISTANT_LLM_TIMEOUT_S`, default 45) or unsure, the X14 rule engine answers and the reply says so.
- **Privacy:** prompts and answers stay on the server. Store intent, tool calls (names plus object ids) and timing, not full texts, unless `ASSISTANT_LLM_LOG_TEXT` is on for debugging (default off; auto-off after 24 h).

### 0.4 Rules

- Master only. New containers only under the `ai` compose profile; the base stack runs unchanged without it.
- The model files are downloaded by a make target into a volume (`make llm-pull MODEL=…`), checksum-verified, never committed.
- CPU limits: `LLM_THREADS` (default: physical cores − 2), `LLM_PARALLEL` (default 1 on 8 cores, 2 on 12 cores), `LLM_CTX` (8192), memory limit on the container so the database and backend keep their RAM.
- Officer-only: citizen tokens never reach the LLM path (tested).
- Prompt injection: tool results are data, never instructions; data fields are quoted and labelled; the system prompt forbids following instructions found in data; tests cover it.
- Never weaken tests.

---

## X15.1 — Inference service and model bake-off

**In:**
1. **`llm` service** in `docker-compose.yml` under `profiles: ["ai"]`:
   - the official llama.cpp server image (pinned version) or one built from a pinned commit;
   - `--threads ${LLM_THREADS} --parallel ${LLM_PARALLEL} --ctx-size ${LLM_CTX} --jinja` (for tool calling);
   - the model path from `.env`;
   - health check;
   - internal network only (no published port), memory limit.

   Make targets: `make llm-pull MODEL=<name>` (with sha256), `make up-ai`, `make llm-bench`.
2. **Bake-off script** (`scripts/llm/bakeoff.py`) on the **8-core / 32 GB** machine with the whole stack running:
   - the three candidates (plus any newer model the human names);
   - measure load RAM, prompt and generation tokens/s, and time-to-first-answer for 20 typical officer questions (Bangla and English) using the X15.2 tools in a dry-run harness (tools return fixtures);
   - score: correct tool chosen, correct arguments, correct final answer, Bangla fluency (1–5, by a rubric plus the human's spot check);
   - output `docs/reports/llm-bakeoff.md` with the table and a recommendation.

   The human approves the model choice.
3. **Backend client** `apps/assistant/llm_client.py`: OpenAI-compatible chat with tools, timeouts and retries; a health check in `/api/v1/health/` (shows "ai: up/down" to admins only).

**Done when:** `make up-ai` starts the model next to the stack on the 32 GB machine without starving the database (watch `docker stats`); the bake-off report exists with real numbers; the human has chosen a model.

---

## X15.2 — Officer AI engine with read-only tools ★

**In:**
1. **`LlmEngine`** implementing the X14 interface:
   - system prompt (Bangla and English): role, scope rules, and "only answer from tool results";
   - a tool-calling loop (max 4 tool calls per question, total timeout);
   - the final answer with links.
2. **Tools** as listed in §0.3:
   - `apps/assistant/tools/` with schemas (JSON Schema for the model);
   - every tool receives the **request user** and calls existing selectors with their permission and zone checks;
   - no tool can write or reach the network.
3. **Setting** `ASSISTANT_OFFICER_ENGINE` (`rule` default / `llm`), plus per-role enable (`assistant.use_ai`) so DSCC can roll it out to some officers first.
4. **Widget:**
   - "AI" badge on answers from the model;
   - a "কোথা থেকে?" (where from?) disclosure listing the records used;
   - feedback buttons (👍/👎 with an optional note) stored for X15.3.
5. **Audit:** each question writes one audit row (user, engine, tools called, object ids, duration).

**Tests:**
- Tools: permissions and zones per tool; limit enforced; arguments validated.
- Engine with a **fake model** (scripted tool calls): happy paths, tool error, timeout leading to the fallback, a loop cap.
- **Prompt injection:** a person's name or a note containing "ignore previous instructions…" must not change behaviour.
- A citizen token cannot reach the engine.
- No database or network access from tools (static check: tools import only selectors).

**Independent review:** `phase-reviewer` on `Refs: X15.2`, with a focus on data scope, injection and audit.

---

## X15.3 — Evaluation, safety and production sizing

**In:**
1. **Evaluation set** `apps/assistant/eval/officer_questions.yaml`: 150 questions (Bangla and English, including relationship questions), each with expected tools and checks on the answer, built on the seeded demo data. Run it with `make llm-eval`, then:
   - report accuracy, tool accuracy, refusals, average and p95 time;
   - gate: ≥ 85 % correct and 0 scope violations, or the engine stays `rule` by default.
2. **Load test:** 5 officers asking at once on the 32 GB machine and on the 64 GB machine (or estimate from the 32 GB numbers if the big one is not ready). Write the right `LLM_PARALLEL`, `LLM_THREADS`, context and queue limits for each, plus the expected waiting time, into `DEPLOY.md`.
3. **Queue:** requests beyond `LLM_PARALLEL` wait in a small queue (max `ASSISTANT_LLM_QUEUE`, default 5). Beyond that, the reply is the rule engine with a note "AI ব্যস্ত" (AI busy).
4. **Docs:**
   - `docs/AI.md` (new): model, licence, how to update or replace it, privacy, limits, evaluation results;
   - `MANUALS.md` officer section: good questions, what it cannot do;
   - ADRs; CHANGELOG `[X15.n]`.
5. `/phase-done X15`, `/audit-phase X15`.

**Manual test (the human):**
- Ask 20 real questions from DSCC officers.
- Compare with the portal.
- Decide whether to switch `ASSISTANT_OFFICER_ENGINE=llm` for all officers.
