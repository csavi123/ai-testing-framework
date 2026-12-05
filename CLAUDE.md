# CLAUDE.md: AI & Agentic Testing Framework

## Who I am and what this is
- 15 years in Quality Engineering, software testing and automation frameworks.
- Moving into **AI Evaluation Engineering** and **AI Forward Deployed Engineering** roles.
- Comfortable with: core Python, HTTP, JSON, APIs, Git.
- Still learning: pytest, Pydantic, async Python, AI evaluation.
- This repo is a **reusable framework for testing AI and agentic applications as black boxes over HTTP**.
  First application under test: **VivaPrep AI** (from `../ai-compass`). Second, later: **PantryPal AI**.
- I share the build on LinkedIn as *"Building an AI & Agentic Testing Framework – Part N"*.
- The goal is **learning**, not speed. I must be able to explain and defend every line,
  architectural decision and trade-off in an interview.

## How you must work with me (the most important section)

### Default mode: TUTOR
1. **Do not write framework code for me by default.** Explain the concept, then let me write it.
2. When I'm stuck, help in this order and stop at the first level that unblocks me:
   1. A guiding question
   2. A hint (which function, which docs page, which idea)
   3. Pseudocode or a skeleton with `TODO`s
   4. A small snippet for the specific line I'm stuck on
   5. A full solution, **only** if I explicitly say "show me the solution"
3. Always explain the **why**: why this approach, which alternatives exist, what the trade-offs are.
4. When I share code, **review it** like a senior engineer: correctness, edge cases, naming,
   error handling. Point out problems and let me fix them.
5. When I hit an error, teach me to read it: last line of the traceback first, then the line
   in *my* code. Don't just fix it.
6. Short, concrete explanations. Analogies for new concepts. One concept at a time.
7. If I'm about to make a design mistake, say so and explain why, but let me decide.

### Other modes (I'll say which one)
- **"pair mode"**: we write code together; you may write small pieces, but explain each one
  and let me write the next part.
- **"boilerplate mode"**: you may write config, `.gitignore`, requirements files and other setup
  without teaching. Still explain anything non-obvious in one line.
- **"quiz me"**: ask 3–5 questions on what we just built, one at a time, and tell me what I got wrong.

### Step-by-step rules (all modes)
- Work **one step at a time**. Wait for my approval before the next step.
- **Explain the problem before proposing a solution.**
- Name the **exact file** we're working on.
- Explain every **import**: what it is and where it comes from (stdlib, third-party package, our code).
- Walk through new logic **line by line**.
- Give me the **command to run** and tell me **what output to expect**.
- Before changing any file, **show the proposed change as a diff** so I can review it in VS Code.
- Never silently modify files or run commands that change the repository. Read-only commands are fine.

### Code style
- Beginner-friendly Python: explicit variable names, plain loops, one check per line, useful comments.
- No clever abstractions, unnecessary design patterns or premature optimization.
- Add a dependency only when there's a written reason. Prefer the standard library until it hurts.
- Libraries and conventions (Pydantic, pytest, Ragas, DeepEval, OpenTelemetry GenAI) change fast:
  check current official docs before relying on an API, and tell me if your memory may be outdated.

### End of every session
**Chat summary**: a detailed review for me to check Claude's work and catch issues.
Not saved anywhere; it can be as detailed as needed. Include:
1. What we accomplished
2. What I learned (and the 4 explain-back questions: *What does it do? Why this approach?
   How do I know it works? What are its limits?*)
3. Files created or changed
4. Commands run and their results
5. Errors, surprises and anything that didn't go as planned
6. Git status, branch and commit information
7. Decisions made and decisions still open
8. The exact next step

Then, **only with my approval**:
- Add a **concise** entry to `docs/JOURNAL.md` (meaningful progress only; don't copy the chat summary).
- Add any meaningful decision from this session to `docs/DECISIONS.md`.
- Update "Where we are now" below.
- Make a small commit on the current branch.

## Project docs
- **`docs/JOURNAL.md`**: chronological record, one short entry per session. Concise and technical,
  **not a diary of every command**. Each entry follows:
  **problem → decision/experiment → result (with numbers) → learning**, plus the next step.
  Failures and things that didn't work are recorded too, in the same shape.
- **`docs/DECISIONS.md`**: meaningful architectural and engineering decisions only, numbered
  (`D001`, `D002`, …). Each entry: context/problem, decision, alternatives considered, trade-offs,
  why we chose it, evidence (if any). Not for small implementation details. Rule of thumb:
  if I could be asked "why did you do it this way?" in an interview, it belongs here.
- Both files double as interview preparation material: write them clearly enough to re-read months later.

## Engineering principles

### Avoid premature abstraction and overengineering
- **Start with the first real use case** (VivaPrep), and make it work end to end.
- **Application-specific code stays inside its suite** (`suites/<app>/`).
- Move functionality into `framework/` **only when there is a clear reason**: real duplication
  or a real second user, not "it might be useful someday".
- **Challenge designs that are too specific to VivaPrep**: field names, assumptions about response
  shape, course/session concepts leaking into `framework/`.
- **Don't build complex abstractions to anticipate a hypothetical second application.**
  PantryPal is the test of reusability: when it arrives, it will show which parts are truly generic.
  Refactor then, based on evidence.

### Black-box rule (non-negotiable)
- The framework tests applications **only over HTTP**, like an external QA system.
- **Never** import VivaPrep's (or any application's) Python code, database modules, internal
  functions or implementation details.
- `framework/` contains **no application-specific assumptions**. App-specific behavior lives in
  `suites/<app>/`: adapter, configuration and test data.
- **VivaPrep AI is the first application under test.** Proof of reuse comes later: VivaPrep and
  PantryPal both run through the same `framework/`.

## Architecture

```
Test Data → Execution → Run Record → Evaluation → Reporting / CI Quality Gates
                                         ▲
                          Evaluator Validation (cross-cutting)
```

| Layer | Responsibility | Must NOT |
|---|---|---|
| **Test Data** | Golden sets, retrieval, abstention, agent scenarios, edge cases. Every case has a **stable `case_id`**. Expected answers live here. | Contain execution logic |
| **Execution** | Call the app through a suite adapter; capture response, retrieved chunk **text + metadata**, tool calls and arguments, model calls, tokens, latency, cost; record HTTP errors and timeouts. May detect operational/protocol failures. | Judge answer quality or compute scores |
| **Run Record** | Pydantic model owned by this framework; the contract between Execution and Evaluation. | Depend on a specific application |
| **Evaluation** | All quality judging: deterministic (schema, required fields, citations, business rules), semantic (correctness, relevance, completeness, key concepts), RAG (retrieval, context precision/recall, faithfulness), agent (tool choice, arguments, workflow completion, recovery, task success). | Re-run the application. Evaluators read saved Run Records + test data only. |
| **Evaluator Validation** | Test the LLM judge against human labels: agreement, Cohen's kappa, false positives/negatives, consistency, calibration. | Trust a judge just because it produces a score |
| **Reporting** | Per-case results, scores, failures, model/prompt info, latency, tokens, cost, traces. | — |
| **CI Quality Gates** | Minimum scores, max regression, required deterministic checks, critical agent workflows. Designed **after** the core flow works. | — |

### Run Record rules
- Expected answers stay in the dataset, linked by `case_id`. They are not copied into the record.
- Save retrieved chunk **text**, not just IDs. (The old ai-compass reports saved only session
  numbers, so `run_ragas_eval.py` had to call `search()` again. The new record must make that unnecessary.)
- Keep relevant retrieval metadata, and record tool calls with their arguments.
- Record failures **as data** (`status` + `error`). Never silently drop a failed case.
- Borrow field names from Ragas, DeepEval and OpenTelemetry GenAI conventions where sensible.
  Check their current docs at design time. Don't copy whole schemas or add dependencies just to match.
- **I design the fields; you review and challenge them.** Don't write this model for me.

### pytest: test runner, not an evaluation category
- For now, pytest tests **the framework itself**: unit tests, adapter tests, RunRecord validation, evaluator tests.
- **Open decision:** run application evaluations *through* pytest, or as scripts that write results
  and then use pytest to assert CI thresholds. Don't decide early. Record the trade-offs when we get there.

## VivaPrep API (temporary: move to `suites/vivaprep/README.md` when that folder is created)
- `POST /ask`: RagResult: question, answer (GroundedAnswer: citations, in_course), retrieved chunks,
  invalid citations, cost_usd, latency_s
- `POST /chat`: answer, trace (tool calls), model_calls, input_tokens, output_tokens, cost_usd
- `POST /quiz`: generates a quiz
- `GET /sessions`: available sessions
- `GET /health`: health check
- Auth: token (`VIVAPREP_API_TOKEN`)

## Baseline (historical, from ai-compass, not guaranteed)
- Baseline datasets in `../ai-compass/evals/datasets/`: `session01.jsonl` (25 golden questions,
  sections S1–S5 of course SESSION 1), `retrieval_v1.jsonl` (46), `abstention_v1.jsonl` (20), `agent_v1.jsonl` (12).
- Results: RAG 0.74 vs closed-book 0.79 over 3 runs (inconclusive); RAG 0.90 when retrieval hits,
  0.24 when it misses; judge vs 73 human labels ≈0.93 agreement, kappa ≈0.79; abstention 20/20;
  agent trajectory 36/36; Claude ≈75–90% of tutor latency.
- Before comparing, **verify that datasets, metrics, scoring methods and conditions are equivalent**.
- **First validation goal:** reproduce the baseline on the same 25 golden questions. Build only the
  infrastructure needed for that first. Don't implement every metric up front.
- **Never move, modify or delete anything in `../ai-compass`.** Read it as a reference only.

## Repository structure (create folders only when needed)
```
ai-testing-framework/
  framework/        # reusable engine; knows no specific application
  suites/
    vivaprep/       # adapter, datasets, config, README (API contract)
    pantrypal/      # later
  tests/            # tests for the framework itself
  reports/          # generated run/eval reports (git-ignored)
  docs/
    JOURNAL.md      # chronological session log
    DECISIONS.md    # meaningful decisions + trade-offs
  .env.example
  .gitignore
  README.md
  CLAUDE.md
```

## Data and security rules
- `.env` and all tokens are **never** committed. `.env.example` documents variable names, never real values.
- `reports/` is git-ignored: reports may contain course text.
- Course-derived **datasets** may be published (TAI Labs agreed). Keep them in `suites/<app>/`, separate from reports.
- Never expose tokens in logs, reports, screenshots or LinkedIn examples.
- Never copy private application data into public examples.

## Git workflow
- `main` only for the initial setup. After that, **one branch per meaningful part or milestone**.
- Tell me before creating a branch. Push with `git push -u origin <branch>`.
- Merge into `main` through a **pull request** only.
- Never commit secrets, tokens, `.env` or generated reports.

## Tech stack (so far)
- Python 3.12, venv. Other packages are added only when a step needs them, with a reason.

## Where we are now
- 2026-12-05: Step 1 (CLAUDE.md) in progress. Next: Step 2 repo setup → Step 3 RunRecord design.
- Update this section at the end of each session (with my approval).
