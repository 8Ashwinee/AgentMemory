from contextvars import ContextVar
from dataclasses import dataclass

from .schemas import DecisionListResult, ResumeResult


@dataclass
class BudgetMeasurement:
    before_bytes: int | None = None


# The MCP SDK may run synchronous tools on a worker thread with a copied context.
measurement: ContextVar[BudgetMeasurement | None] = ContextVar("measurement", default=None)


def _fits(result: DecisionListResult, byte_budget: int) -> bool:
    # MCP renders a pretty-printed JSON text block alongside structured content.
    return len(result.model_dump_json(indent=2).encode("utf-8")) <= byte_budget


def fit_context[Result: DecisionListResult](result: Result, byte_budget: int) -> Result:
    """Fit whole records in the budget while preserving their relative order."""
    size = len(result.model_dump_json(indent=2).encode("utf-8"))
    current = measurement.get()
    if current is not None:
        current.before_bytes = size
    if size <= byte_budget:
        return result

    review_indices = {index for index, item in enumerate(result.decisions) if item.status == "needs_review"}
    # Reserve space for both omission counts before trying to add any items.
    packed = result.model_copy(update={
        "decisions": [],
        "omitted_decisions": len(result.decisions),
        "omitted_review_decisions": len(review_indices),
    })
    if isinstance(packed, ResumeResult) and packed.changes:
        from .session_changes import shorten_changes
        shorten_changes(packed, lambda: _fits(packed, byte_budget))

    if isinstance(packed, ResumeResult) and packed.checkpoint is not None and not _fits(packed, byte_budget):
        packed.checkpoint = None
        packed.checkpoint_omitted = True

    included = []
    # Try warnings first. Sorting the kept items afterward preserves the ranking.
    indices = sorted(range(len(result.decisions)), key=lambda index: index not in review_indices)
    for index in indices:
        packed.decisions.append(result.decisions[index])
        if _fits(packed, byte_budget):
            included.append(index)
        else:
            packed.decisions.pop()

    packed.decisions = [result.decisions[index] for index in sorted(included)]
    packed.omitted_decisions -= len(included)
    packed.omitted_review_decisions -= len(review_indices.intersection(included))
    return packed
