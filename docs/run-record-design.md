# Run Record design

Context: first application is VivaPrep (`POST /ask`, `POST /chat`).
Rule: every field must make sense for any application, not just VivaPrep.
App-specific data goes in `raw_response` or a chunk's `metadata`, never in its own top-level field.

Convention: `None` means "not reported / not available". It is never the same as `0` or `[]`.

## Where the Run Record fits

![What happens during one test execution](images/run-record-flow.png)

## 1. Identity and traceability
| Field | Type | Required? | Why it's needed (who reads it) |
|---|---|---|---|
| `record_id` | `str` | Yes | Unique ID of this record (one per attempt). Lets any single record be referenced unambiguously. |
| `case_id` | `str` | Yes | Links to the test case (e.g. `s1-04`). Evaluators use it to look up `expected_answer` and `key_concepts` in the dataset. |
| `run_id` | `str` | Yes | Groups all records from one run, so run 1 can be compared with run 2 (the baseline used 3 runs). |
| `case_execution_id` | `str` | Yes | Framework-generated. One complete execution of a test case; shared by all its turns and retry attempts. Groups a whole conversation; total case time is computed from it. |
| `turn_index` | `int \| None` | No (None for single-turn `/ask`) | Position of the turn in the conversation, **starting at 1**. Attempts of one turn are grouped by `case_execution_id` + `turn_index`. |
| `attempt_number` | `int` | Yes | Which attempt this is for the turn, **starting at 1**. Retries are kept, never overwritten. |
| `is_final_attempt` | `bool` | Yes | Whether this was the final attempt for that turn. Answer-quality evaluation uses only successful final attempts. |
| `suite` | `str` | Yes | Which application was tested (e.g. `"vivaprep"`). Reports filter by it. |
| `endpoint` | `str` | Yes | Which capability was tested: `/ask` (RAG) vs `/chat` (agent). Decides which evaluators apply. |
| `dataset` | `str` | Yes | Dataset file and version (e.g. `session01.jsonl@9714f98`). Proves which test data produced this result (D001). |
| `started_at` | `datetime` (UTC wall-clock) | Yes | When the attempt started. Explains score changes over time. |
| `completed_at` | `datetime` (UTC wall-clock) | Yes | When the attempt ended (success or failure). With `started_at`, gives total case time across retries. |

## 2. Request and response
| Field | Type | Required? | Why it's needed (who reads it) |
|---|---|---|---|
| `input` | `str` | Yes | The user's question as sent. Evaluators judge the answer against it (relevance, correctness). |
| `request_payload` | `dict` | Yes | The exact JSON body sent, **without auth headers or token**. For multi-turn, includes the full message history sent for that turn. Lets a run be reproduced and debugged. |
| `response` | `str \| None` | No (None when the call failed) | The answer text. The main thing semantic evaluators judge. |
| `citations` | `list[Citation] \| None` | No (None = app doesn't return citations; `[]` = answer cited nothing) | Citations normalized by the adapter (D004). A deterministic evaluator checks each quote against the cited chunk in `retrieved_contexts`. |
| `raw_response` | `dict \| None` | No (None when there was no parseable body) | The full response body. Keeps app-specific fields (e.g. VivaPrep's `in_course`, `invalid_citations`) without adding them to the framework. |

## 3. Retrieved context and tool calls
| Field | Type | Required? | Why it's needed (who reads it) |
|---|---|---|---|
| `retrieved_contexts` | `list[RetrievedChunk] \| None` | No (None = app didn't report retrieval; `[]` = retrieved nothing) | Chunk **text** the answer was based on. Faithfulness and context precision/recall evaluators need it without re-running retrieval. |
| `tool_calls` | `list[ToolCall] \| None` | No (None = not an agent call) | What the agent did, in order. Agent evaluators judge tool choice, arguments and recovery. |

**`RetrievedChunk`**
| Field | Type | Required? | Why |
|---|---|---|---|
| `text` | `str` | Yes | The content the model actually saw. The fix for the old "IDs only" problem. |
| `source_id` | `str \| None` | No | Identifies the chunk/document, for retrieval hit/miss checks. |
| `rank` | `int \| None` | No | Position in the results (1 = top). Needed for precision@k-style metrics. If the app sends no rank, the adapter uses list order (D004). |
| `score` | `float \| None` | No | Retriever similarity score, if reported. Useful for debugging misses. |
| `metadata` | `dict` | No (default `{}`) | App-specific details (e.g. VivaPrep's session/section). Kept, but not part of the framework's contract. |

**`ToolCall`**
| Field | Type | Required? | Why |
|---|---|---|---|
| `name` | `str` | Yes | Which tool. Evaluators check "right tool". |
| `arguments` | `dict` | Yes (may be `{}`) | What it was called with. Evaluators check "right arguments". |
| `result` | `str \| None` | No | What the tool returned, if the trace includes it. Shows whether the agent used the result. |
| `error` | `str \| None` | No | Tool failure message. Needed to judge failure handling and recovery. |

**`Citation`** (added 2026-12-14, D004)
| Field | Type | Required? | Why |
|---|---|---|---|
| `source_id` | `str \| None` | No (None if the reference can't be resolved) | Which retrieved chunk is cited; joins to `RetrievedChunk.source_id`. |
| `quote` | `str \| None` | No (None if the app cites without quoting) | The exact text the answer relies on; lets an evaluator check it appears in the chunk. |

## 4. Status and errors
| Field | Type | Required? | Why it's needed (who reads it) |
|---|---|---|---|
| `status` | one of `"success"`, `"error"` | Yes | Overall execution outcome. Answer-quality evaluation uses only successful final attempts; errors are counted in execution reliability metrics. A refusal/abstention is `"success"`. |
| `http_status` | `int \| None` | No (None on timeout / connection error) | Tells a 401 (bad token) apart from a 500 (server bug) or 429 (rate limit). Can be 200 on an `application_error`. |
| `error_type` | one of `"timeout"`, `"http_error"`, `"connection_error"`, `"invalid_response"`, `"application_error"`, or None | No (only when status = `"error"`) | Controlled framework-level failure category. Reports group and count failures by it. `invalid_response` = got a reply but it couldn't be parsed (a protocol failure, not a quality judgment). App-specific codes stay in `raw_response`; the suite adapter maps them. |
| `error_message` | `str \| None` | No (only when status = `"error"`) | Human-readable explanation of what went wrong, for debugging. **Must never contain the token.** |

## 5. Cost, tokens, timing
| Field | Type | Required? | Why it's needed (who reads it) |
|---|---|---|---|
| `latency_s` | `float` | Yes | This attempt's duration only, measured **by the framework** with a monotonic clock, end to end, including network. Always available, even on timeout. |
| `app_latency_s` | `float \| None` | No | Latency **reported by the app**. Comparing it with `latency_s` shows network/overhead time. |
| `cost_usd` | `float \| None` | No (None = not reported, not free) | Reported cost of the call. Reports sum it per run. |
| `input_tokens` | `int \| None` | No | Reported prompt tokens. Explains cost and latency changes. |
| `output_tokens` | `int \| None` | No | Reported completion tokens. Long answers cost more and take longer. |
| `model_calls` | `int \| None` | No | How many LLM calls the app made (agents can make several). Explains cost per question. |

## 6. Model and configuration
| Field | Type | Required? | Why it's needed (who reads it) |
|---|---|---|---|
| `framework_version` | `str` | Yes | Git commit of this framework. If scores change, rules out (or in) a framework change. |
| `run_config` | `dict` | Yes (may be `{}`) | Settings the framework used: timeout, retries, base URL host (no token). Explains differences between runs. |
| `app_version` | `str \| None` | No | Application version, **only if the app exposes it** (e.g. via `/health`). |
| `model` | `str \| None` | No | Model name, **only if the app reports it**. |

**Black-box limit:** the framework can only record what the app exposes. If prompt version or model aren't returned, scores can't be tied to them. The fix is to ask the app to expose them (e.g. in `/health`), not to read its code.

## Check: does a timeout fit?
    record_id: "rec-0001", case_id: "s1-04", run_id: "2026-12-06-r1", case_execution_id: "exec-0001",
    turn_index: None, attempt_number: 1, is_final_attempt: True,
    suite: "vivaprep", endpoint: "/ask", dataset: "session01.jsonl@9714f98",
    started_at: "2026-12-06T10:15:02Z", completed_at: "2026-12-06T10:15:32Z",
    input: "Walk through what one forward pass does...", request_payload: {"question": "..."},
    response: None, citations: None, raw_response: None,
    retrieved_contexts: None, tool_calls: None,
    status: "error", http_status: None, error_type: "timeout", error_message: "No response after 30s",
    latency_s: 30.0, app_latency_s: None, cost_usd: None, input_tokens: None, output_tokens: None, model_calls: None,
    framework_version: "d846697", run_config: {"timeout_s": 30}, app_version: None, model: None
→ Fits. Every required field can be filled even though the call failed.

## Open questions (to decide in review)
1. **Per-record vs per-run fields:** `framework_version`, `run_config`, `app_version`, `model` repeat in every record. Keep them per record (each record is self-contained) or move them to a separate run file (no duplication)?
   - **Decided:** keep all four in every RunRecord for the initial implementation.
   - **Why:** each record is self-contained and understandable on its own. The duplication is accepted; a separate run-level manifest can be introduced later if needed.
2. **Multi-turn `/chat`:** `input` is one string. Agent scenarios have several `turns`. One record per turn, or a list of messages?
   - **Decided:** one RunRecord per conversation turn.
   - **New field:** `turn_index` (the turn's position in the conversation, **starting at 1**, like `attempt_number`). `None` for single-turn `/ask`.
   - For an agent scenario, **one test case represents the entire conversation**. All its turns share one `case_execution_id` (see Q4), which identifies one conversation execution.
   - Each turn has its own `input`, `response`, `retrieved_contexts` and `tool_calls`.
   - `request_payload` preserves the **actual message history sent** for that turn, not just the latest user message.
   - **Why:** allows turn-level evaluation now, and conversation-level evaluation later by grouping on `case_execution_id`.
   - **`conversation_id` dropped:** it would always equal `case_execution_id`, so it is redundant. Grouping does not depend on the application returning a session ID.
3. **Naming:** compare with current Ragas (`user_input`, `response`, `retrieved_contexts`), DeepEval (`input`, `actual_output`, `retrieval_context`, `tools_called`) and OpenTelemetry GenAI (`gen_ai.usage.input_tokens`, `gen_ai.request.model`) docs before fixing names → D002. **Decided: see D002 and "Conventions checked" below.**
4. **Retries:** if a call is retried, record only the final attempt, or every attempt?
   - **Decided:** record every attempt. Failed attempts are never overwritten by a successful retry.
   - **New fields:** `record_id` (unique per record), `attempt_number` (which attempt this is), `is_final_attempt` (whether this was the final attempt for that turn).
   - All attempts for the same test case share the same `case_id`.
   - Individual attempt latency is recorded separately from total case execution time.
   - **Why:** retries hide flakiness; keeping every attempt makes it measurable.
   - **Execution grouping:** `case_execution_id` is a framework-generated ID representing **one complete execution of a test case**. For an agent scenario, all turns and all retry attempts within that conversation share it. This avoids ambiguity when the same case runs more than once within a `run_id`.
   - **Grouping keys:**
     - one case execution (whole conversation): `case_execution_id`
     - attempts of one turn: `case_execution_id` + `turn_index` (for `/ask`, `turn_index` is `None`, so it is just `case_execution_id`)
   - **`is_final_attempt`** identifies the final attempt for **that specific turn**, not the entire conversation or the test case definition.
   - **Total case execution time:** no `case_latency_s` field. It is calculated by grouping attempts on `case_execution_id`, from the earliest `started_at` to the latest `completed_at` (includes time between retries). Each attempt record gets a `completed_at`; `latency_s` stays the individual attempt's duration.
   - **Timing sources:** `started_at` and `completed_at` are UTC wall-clock times (when it happened). `latency_s` is measured with a monotonic clock (how long it took), because wall-clock time can jump (e.g. clock sync) and give wrong durations.
   - **Evaluation and reporting rule:**
     - Answer-quality evaluation uses **successful final attempts only** (`is_final_attempt = true` and `status = "success"`).
     - Failed final attempts are reported separately in **execution reliability metrics**. They are never silently excluded from reporting.
     - **Answer quality and execution success have separate denominators**: e.g. (single-turn) "quality 0.80 over 23 answered cases" and "execution success 23/25".
     - **Multi-turn (intended; details deferred to the agent-evaluation design):** answer quality is evaluated **per turn**, using only the successful final attempt for that turn; its denominator is successful final responses. Execution success is evaluated **per complete `case_execution_id`**: a case execution succeeds only when all required turns succeed.
     - **Reporting principle (single-turn and multi-turn):** Always report answer quality alongside execution success rate, so execution failures aren't hidden by the quality average.
     - Reliability and retry reporting can use all attempts.
     - Failed attempts remain available as evidence and are never overwritten.
5. **Status vs. error type:** should `status` represent the overall execution outcome, while `error_type` identifies the failure category?
   - **Decided direction:**
     - `status`: two framework-level values only: `"success"` or `"error"`.
     - `error_type`: controlled framework-level vocabulary only: `timeout`, `http_error`, `connection_error`, `invalid_response`, `application_error`.
     - `error_message`: human-readable explanation.
     - `http_status`: HTTP status code, kept separately.
   - **Key scenario:** VivaPrep returns HTTP 200 but the body indicates an application error →
     `status = "error"`, `error_type = "application_error"`, `http_status = 200`.
   - **Why:** today `status` and `error_type` repeat most values, and an HTTP 200 error has no correct `status`.
   - **Decided points:**
     - **No arbitrary app-specific categories in `error_type`.** Application-specific error codes are preserved in `raw_response`, which keeps the original application response intact; the suite adapter identifies application-specific errors and maps them to the appropriate framework-level category.
     - **Application-specific error detection belongs in the suite adapter**, not the generic framework.
     - **A successful refusal or abstention is not an execution error** (`status = "success"`). Evaluation determines whether the refusal was appropriate.
   - Applied to the schema tables (2026-12-06).

## Schema changes from Q1–Q5 (applied to the tables 2026-12-06)
| Group | Change | Source |
|---|---|---|
| 1. Identity | **Add** `record_id` (`str`, required, unique per record) | Q4 |
| 1. Identity | **Add** `case_execution_id` (`str`, required, framework-generated; one complete execution of a test case, shared by all its turns and retry attempts) | Q2, Q4 |
| 1. Identity | **Add** `turn_index` (`int \| None`, starts at 1; None for `/ask`) | Q2 |
| 1. Identity | **Add** `attempt_number` (`int`, required, starts at 1) | Q4 |
| 1. Identity | **Add** `is_final_attempt` (`bool`, required; final attempt for that turn) | Q4 |
| 1. Identity | **Add** `completed_at` (`datetime` UTC wall-clock, required) | Q4 |
| 1. Identity | **Clarify** `started_at` = UTC wall-clock time | Q4 |
| 2. Request/response | **Reword** `request_payload`: for multi-turn, the full message history sent for that turn | Q2 |
| 4. Status/errors | **Change** `status` to `"success"` / `"error"` | Q5 |
| 4. Status/errors | **Restrict** `error_type` to `timeout`, `http_error`, `connection_error`, `invalid_response`, `application_error` | Q5 |
| 5. Timing | **Clarify** `latency_s` = this attempt's duration only, measured with a monotonic clock | Q4 |
| 6. Model/config | No change: all four fields stay per record | Q1 |
| Timeout check | Add the new fields; use `status: "error"` | All |

## Schema changes after the first real `/ask` response (2026-12-14)
| Group | Change | Source |
|---|---|---|
| 2. Request/response | **Change** `citations` from `list[str]` to `list[Citation]` (`source_id`, `quote`) | D004 |
| 3. Retrieved context | **Clarify** `rank`: adapter derives it from list order when the app sends none | D004 |

## Future questions (deferred)
- **Conversation continuation (Part 3, Execution):** if a turn's final attempt fails, does the conversation continue? Later turns' message history would be missing that turn's answer. Execution-policy decision; no schema fields for it now.

## Conventions checked (2026-12-06)
| Run Record | Ragas | DeepEval | OpenTelemetry GenAI (Development status) |
|---|---|---|---|
| `input` | `user_input` | `input` | — |
| `response` | `response` | `actual_output` | — |
| `retrieved_contexts` | `retrieved_contexts` (list of str) | `retrieval_context` | `gen_ai.retrieval.documents` |
| `tool_calls[].name` / `.arguments` / `.result` | `ToolCall.name` / `.args` | `ToolCall.name` / `.input_parameters` / `.output` | `gen_ai.tool.name` / `.call.arguments` / `.call.result` |
| `input_tokens` / `output_tokens` | — | — | `gen_ai.usage.input_tokens` / `output_tokens` |
| `cost_usd` / `latency_s` | — | `token_cost` / `completion_time` | — |
| `error_type` | — | — | `error.type` (Stable) |
| expected answer (stays in dataset) | `reference` | `expected_output` | — |

Sources: docs.ragas.io (eval_sample), deepeval.com/docs (evaluation-test-cases, multiturn), github.com/open-telemetry/semantic-conventions-genai.
