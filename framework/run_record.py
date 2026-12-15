"""Run Record models: the contract between Execution and Evaluation.

Design: docs/run-record-design.md
"""

from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class RetrievedChunk(BaseModel):
    """One piece of retrieved context: the text the model actually saw."""

    # Reject unknown fields, so a typo like "txt" fails instead of being silently dropped.
    #ConfigDict is a Pydantic feature used to configure how a model behaves.Think of it as a set of rules for your model.

    model_config = ConfigDict(extra="forbid")

    # Required: the content itself. Evaluators need the text, not just an ID.
    text: str

    # Optional: identifies the chunk/document, for retrieval hit/miss checks.
    source_id: str | None = None

    # Optional: position in the results. When present, 1 = top, so 0 or negatives are invalid.
    rank: int | None = Field(default=None, ge=1)

    # Optional: retriever similarity score, if the app reports it.
    score: float | None = None

    # App-specific details (e.g. session/section). A new empty dict for every chunk.
    #default_factory=dict ensures that each chunk gets its own independent dictionary.
    metadata: dict = Field(default_factory=dict)


class ToolCall(BaseModel):
    """One tool invocation made by the agent: which tool, with what arguments, and what came back."""

    # Reject unknown fields, so a typo like "args" fails instead of being silently dropped.
    model_config = ConfigDict(extra="forbid")

    # Required: which tool was called. Evaluators check "right tool".
    name: str

    # Required (may be {}): what the tool was called with. Evaluators check "right arguments".
    # No default on purpose: if the adapter forgets to pass it, validation fails
    # instead of silently recording {}.
    arguments: dict

    # Optional: what the tool returned, if the trace includes it.
    result: str | None = None

    # Optional: why the tool call failed. Needed to judge failure handling and recovery.
    error: str | None = None


class Citation(BaseModel):
    """One citation in the answer: which retrieved chunk it points to, and the quoted text."""

    # Reject unknown fields, so a typo like "qoute" fails instead of being silently dropped.
    model_config = ConfigDict(extra="forbid")

    # Which retrieved chunk is cited; matches RetrievedChunk.source_id so Evaluation can join them.
    # None if the app's reference can't be resolved to a retrieved chunk.
    source_id: str | None = None

    # The exact text the answer relies on; needed to check the quote really appears in the chunk.
    # None if the app cites without quoting.
    quote: str | None = None


class RunRecord(BaseModel):
    """Captures the evidence and outcome of one test execution attempt.

    One record = one attempt of one turn of one test case. It stores evidence only:
    expected answers stay in the dataset (linked by case_id), and judging happens in Evaluation.
    """

    model_config = ConfigDict(extra="forbid")

    # --- 1. Identity and traceability ---
    # Unique ID of this record (one per attempt).
    record_id: str
    # Links to the test case; evaluators look up expected answers by it.
    case_id: str
    # Groups all records from one run, so runs can be compared.
    run_id: str
    # One complete execution of a test case; shared by all its turns and retry attempts.
    case_execution_id: str
    # Turn position in a conversation, starting at 1. None for single-turn calls (/ask).
    turn_index: int | None = Field(default=None, ge=1)
    # Attempt number for this turn, starting at 1. Retries are kept, never overwritten.
    attempt_number: int = Field(ge=1)
    # True for the last attempt of this turn.
    is_final_attempt: bool

    # Which application and capability were tested, with which dataset version.
    suite: str
    endpoint: str
    dataset: str

    # When the attempt started and ended. AwareDatetime rejects timestamps without a timezone.
    started_at: AwareDatetime  #timezone-aware datetime
    completed_at: AwareDatetime

    # --- 2. Request and response ---
    # The user's message as sent.
    input: str
    # Exact JSON body sent (never auth headers or tokens). Multi-turn: full message history.
    request_payload: dict
    # The answer text. None when the call failed.
    response: str | None = None
    # Citations from the answer, normalized by the adapter (e.g. VivaPrep block -> source_id).
    # None if the app doesn't return citations; [] if the answer cited nothing.
    citations: list[Citation] | None = None
    # Full response body, kept intact. App-specific fields and error codes live here.
    raw_response: dict | None = None

    # --- 3. Retrieved context and tool calls ---
    # None = the app didn't report retrieval; [] = retrieval found nothing.
    retrieved_contexts: list[RetrievedChunk] | None = None
    # None = not an agent call; [] = the agent made no tool calls.
    tool_calls: list[ToolCall] | None = None

    # --- 4. Status and errors ---
    # Overall execution outcome. A refusal/abstention is "success"; Evaluation judges it.
    status: Literal["success", "error"]
    # Controlled failure category. The suite adapter maps app-specific errors onto these.
    error_type: (
        Literal["timeout", "http_error", "connection_error", "invalid_response", "application_error"]
        | None
    ) = None
    # Human-readable explanation. Must never contain the token.
    error_message: str | None = None
    # HTTP status code, if a response arrived (can be 200 on an application_error).
    http_status: int | None = Field(default=None, ge=100, le=599)

    # --- 5. Cost, tokens, timing ---
    # This attempt's duration, measured by the framework (monotonic clock). Always present.
    latency_s: float = Field(ge=0)
    # Values reported by the app. None = not reported (not the same as 0).
    app_latency_s: float | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    model_calls: int | None = Field(default=None, ge=0)

    # --- 6. Model and configuration ---
    # Git commit of this framework.
    framework_version: str
    # Settings the framework used (timeout, retries, host). Never the token.
    run_config: dict
    # Only if the app exposes them (black-box limit).
    app_version: str | None = None
    model: str | None = None

    # --- Cross-field rules (checked after all fields are valid) ---
    @model_validator(mode="after")
    def check_error_fields_match_status(self):
        if self.status == "error":
            if self.error_type is None:
                raise ValueError("status is 'error', so error_type must be set")
        if self.status == "success":
            if self.error_type is not None:
                raise ValueError("status is 'success', so error_type must be None")
            if self.error_message is not None:
                raise ValueError("status is 'success', so error_message must be None")
        return self

    @model_validator(mode="after")
    def check_completed_after_started(self):
        if self.completed_at < self.started_at:
            raise ValueError("completed_at must not be earlier than started_at")
        return self

