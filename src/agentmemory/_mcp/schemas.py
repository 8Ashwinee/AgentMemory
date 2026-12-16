from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from ..evidence import MAX_EVIDENCE_FILES


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class StoreRequest(ToolRequest):
    title: Annotated[str, Field(min_length=1, max_length=256)]
    body: Annotated[str, Field(min_length=1, max_length=4096)]
    decision_key: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    decision_value: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    evidence_paths: list[Annotated[str, Field(min_length=1, max_length=512)]] = Field(
        default_factory=list, max_length=MAX_EVIDENCE_FILES
    )


class GetRequest(ToolRequest):
    decision_id: Annotated[int, Field(ge=1, le=2**63 - 1)]


ContextBudget = Annotated[int, Field(
    ge=1024, le=32768, description="Maximum UTF-8 bytes for the memory response JSON.",
)]
DEFAULT_CONTEXT_BUDGET = 8192


class SearchRequest(ToolRequest):
    query: Annotated[str, Field(min_length=1, max_length=512)]
    limit: Annotated[int, Field(ge=1, le=10)] = 5
    mode: Literal["lexical", "semantic", "hybrid"] = "lexical"
    byte_budget: ContextBudget = DEFAULT_CONTEXT_BUDGET


SessionID = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
CheckpointLine = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
DecisionID = Annotated[int, Field(ge=1, le=2**63 - 1)]


class CheckpointContent(ToolRequest):
    objective: CheckpointLine
    completed: list[CheckpointLine] = Field(default_factory=list, max_length=5)
    remaining: list[CheckpointLine] = Field(default_factory=list, max_length=5)
    blockers: list[CheckpointLine] = Field(default_factory=list, max_length=3)
    decision_ids: list[DecisionID] = Field(default_factory=list, max_length=5)


class CheckpointRequest(CheckpointContent):
    request_key: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
    session_id: SessionID | None = None


class ResumeRequest(ToolRequest):
    include_changes: bool = False
    session_id: SessionID | None = None
    checkpoint_id: SessionID | None = None
    byte_budget: ContextBudget = DEFAULT_CONTEXT_BUDGET


class CheckpointReceipt(BaseModel):
    session_id: str
    checkpoint_id: str
    git_commit: str | None


class StoreResult(BaseModel):
    decision_id: int


class DecisionResult(BaseModel):
    decision_id: int
    status: Literal["available", "needs_review"]
    untrusted_data: Literal[True] = True
    title: str | None = None
    body: str | None = None
    truncated: bool = False
    git_commit: str | None = None
    review_reasons: list[str] = Field(default_factory=list)


class DecisionListResult(BaseModel):
    decisions: list[DecisionResult]
    omitted_decisions: int = Field(default=0, exclude_if=lambda count: count == 0)
    omitted_review_decisions: int = Field(default=0, exclude_if=lambda count: count == 0)


class SearchResult(DecisionListResult):
    pass


class ResumeResult(CheckpointReceipt, DecisionListResult):
    changes: dict | None = Field(default=None, exclude_if=lambda value: value is None)
    status: Literal["available", "needs_review"]
    untrusted_data: Literal[True] = True
    decisions: list[DecisionResult] = Field(default_factory=list)
    checkpoint: CheckpointContent | None = None
    checkpoint_omitted: bool = Field(default=False, exclude_if=lambda omitted: not omitted)
    unavailable_decision_ids: list[int] = Field(default_factory=list)
    review_reasons: list[str] = Field(default_factory=list)
