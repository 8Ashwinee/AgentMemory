from .schemas import DecisionListResult, ResumeResult


def _fits(result: DecisionListResult, byte_budget: int) -> bool:
    # MCP renders a pretty-printed JSON text block alongside structured content.
    return len(result.model_dump_json(indent=2).encode("utf-8")) <= byte_budget


def fit_context[Result: DecisionListResult](result: Result, byte_budget: int) -> Result:
    """Fit whole records in the budget while preserving their relative order."""
    if _fits(result, byte_budget):
        return result

    review_indices = {index for index, item in enumerate(result.decisions) if item.status == "needs_review"}
    # Reserve space for both omission counts before trying to add any items.
    packed = result.model_copy(update={
        "decisions": [],
        "omitted_decisions": len(result.decisions),
        "omitted_review_decisions": len(review_indices),
    })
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
