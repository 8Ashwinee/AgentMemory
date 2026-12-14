import math
from statistics import mean


def summarize_relevance(
    results: list[tuple[set[int], list[dict]]], limit: int
) -> dict[str, float | int | None]:
    precision, recall, reciprocal_rank, abstention = [], [], [], []
    for relevant, decisions in results:
        active = {
            rank: item["decision_id"]
            for rank, item in enumerate(decisions, start=1)
            if item["status"] == "available"
        }
        if not relevant:
            abstention.append(not active)
            continue
        hits = [rank for rank, decision_id in active.items() if decision_id in relevant]
        precision.append(len(hits) / limit)
        recall.append(len(hits) / len(relevant))
        reciprocal_rank.append(1 / hits[0] if hits else 0.0)
    return {
        "labeled_queries": len(precision),
        "no_active_match_queries": len(abstention),
        "precision_at_k": round(mean(precision), 4) if precision else None,
        "recall_at_k": round(mean(recall), 4) if recall else None,
        "mrr": round(mean(reciprocal_rank), 4) if reciprocal_rank else None,
        "abstention_accuracy": round(mean(abstention), 4) if abstention else None,
    }


def timing_percentiles(samples_ms: list[float]) -> dict[str, float | int]:
    ordered = sorted(samples_ms)
    return {
        "samples": len(ordered),
        "p50_ms": round(ordered[math.ceil(0.5 * len(ordered)) - 1], 2),
        "p95_ms": round(ordered[math.ceil(0.95 * len(ordered)) - 1], 2),
    }
