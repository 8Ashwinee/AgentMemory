from pathlib import Path

from ..conflicts import ConflictPeers, conflict_reason
from ..evidence import MAX_EVIDENCE_FILES, DecisionEvidence, GitCheckout, current_checkout, review_reasons
from ..project import ProjectResolutionError
from .schemas import DecisionResult


def _checkout(worktree: Path) -> GitCheckout | None:
    try:
        return current_checkout(worktree)
    except ProjectResolutionError:
        return None


def _decision_result(
    row: dict[str, int | str],
    evidence: DecisionEvidence | None,
    checkout: GitCheckout | None,
    *,
    peers: ConflictPeers,
    body_limit: int,
) -> DecisionResult:
    decision_id = int(row["id"])
    commit = evidence.commit if evidence else None
    def review(item: DecisionEvidence) -> list[str]:
        try:
            return (
                review_reasons(checkout, item)
                if checkout is not None else ["Current Git worktree could not be verified."]
            )
        except ProjectResolutionError:
            return ["Current Git history could not be verified."]

    reasons = review(evidence) if evidence is not None else []
    if not reasons:
        conflict = conflict_reason(peers, review)
        if conflict:
            reasons.append(conflict)
    if reasons:
        return DecisionResult(
            decision_id=decision_id,
            status="needs_review",
            git_commit=commit,
            review_reasons=[reason[:512] for reason in reasons[:MAX_EVIDENCE_FILES + 1]],
        )
    title, body = str(row["title"]), str(row["body"])
    return DecisionResult(
        decision_id=decision_id,
        status="available",
        title=title[:256],
        body=body[:body_limit],
        truncated=len(title) > 256 or len(body) > body_limit,
        git_commit=commit,
    )
