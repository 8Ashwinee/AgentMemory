import sqlite3
from collections.abc import Callable
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from ..checkpoints import CheckpointPayload, find_checkpoint, save_checkpoint
from ..database.store import find_git_project_id, register_git_project
from ..evidence import DecisionEvidence, review_reasons
from ..project import GitProject, ProjectResolutionError
from ..storage import get_conflict_peers, get_decision, get_decision_evidence
from .context_budget import fit_context
from .database import _read_database, _write_database
from .review import _checkout, _decision_result
from .schemas import CheckpointContent, CheckpointReceipt, CheckpointRequest, ResumeRequest, ResumeResult


def register_session_tools(
    server: MCPServer,
    worktree: Path,
    project: GitProject,
    database_path: Path,
    *,
    create_parent: bool,
    check_binding: Callable[[], None],
) -> None:
    @server.tool(annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False,
    ))
    def session_checkpoint(request: CheckpointRequest) -> CheckpointReceipt:
        """Save a session handoff. Reuse the same request key only to retry a write."""
        check_binding()
        checkout = _checkout(worktree)
        payload: CheckpointPayload = {
            "objective": request.objective,
            "completed": request.completed,
            "remaining": request.remaining,
            "blockers": request.blockers,
            "decision_ids": list(dict.fromkeys(request.decision_ids)),
        }
        try:
            with _write_database(database_path, create_parent=create_parent) as connection:
                project_id = register_git_project(connection, project)
                checkpoint = save_checkpoint(
                    connection,
                    project_id=project_id,
                    request_key=request.request_key,
                    session_id=request.session_id,
                    git_commit=checkout.commit if checkout else None,
                    payload=payload,
                )
        except (LookupError, ValueError) as error:
            raise ToolError(str(error)) from error
        except (OSError, sqlite3.Error) as error:
            raise ToolError("Could not save the session checkpoint.") from error
        return CheckpointReceipt(
            session_id=checkpoint.session_id,
            checkpoint_id=checkpoint.checkpoint_id,
            git_commit=checkpoint.git_commit,
        )

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def session_resume(request: ResumeRequest) -> ResumeResult:
        """Set include_changes for committed changes. Supply exactly one ID. Use session_id for its latest checkpoint or checkpoint_id for a specific one."""
        check_binding()
        if (request.session_id is None) == (request.checkpoint_id is None):
            raise ToolError("Provide exactly one of session_id or checkpoint_id.")

        decisions = []
        unavailable_ids = []
        try:
            with _read_database(database_path) as connection:
                project_id = find_git_project_id(connection, project) if connection is not None else None
                if connection is None or project_id is None:
                    raise ToolError("Checkpoint not found.")
                checkpoint = find_checkpoint(
                    connection, project_id,
                    session_id=request.session_id, checkpoint_id=request.checkpoint_id,
                )
                if checkpoint is None:
                    raise ToolError("Checkpoint not found.")
                for decision_id in checkpoint.payload["decision_ids"]:
                    row = get_decision(connection, project_id, decision_id)
                    if row is None:
                        unavailable_ids.append(decision_id)
                    else:
                        evidence = get_decision_evidence(connection, project_id, decision_id)
                        peers = get_conflict_peers(connection, project_id, decision_id)
                        decisions.append((row, evidence, peers))
        except (OSError, sqlite3.Error) as error:
            raise ToolError("Could not read the session checkpoint.") from error

        checkout = _checkout(worktree)
        if checkpoint.git_commit is None or checkout is None:
            reasons = ["Checkpoint Git history could not be verified."]
        else:
            try:
                reasons = review_reasons(checkout, DecisionEvidence(checkpoint.git_commit, ()))
            except ProjectResolutionError:
                reasons = ["Checkpoint Git history could not be verified."]
        changes = None
        if request.include_changes:
            from ..git_intelligence.session_changes import compare_commit

            check_binding()
            with _read_database(database_path) as connection:
                if connection is None or find_git_project_id(connection, project) != project_id:
                    raise ToolError("Project changed.")
                changes = compare_commit(checkout, checkpoint.git_commit, connection, project_id)
            check_binding()
            if _checkout(worktree) != checkout:
                raise ToolError("Checkout changed. Retry.")
        result = ResumeResult(
            changes=changes,
            session_id=checkpoint.session_id,
            checkpoint_id=checkpoint.checkpoint_id,
            git_commit=checkpoint.git_commit,
            status="needs_review" if reasons else "available",
            checkpoint=None if reasons else CheckpointContent.model_validate(checkpoint.payload),
            decisions=[] if reasons else [
                _decision_result(row, evidence, checkout, peers=peers, body_limit=512)
                for row, evidence, peers in decisions
            ],
            unavailable_decision_ids=[] if reasons else unavailable_ids,
            review_reasons=reasons,
        )
        return fit_context(result, request.byte_budget)
