import sqlite3
from collections.abc import Callable
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from ..database.store import find_git_project_id, register_git_project
from ..embedding_model import SemanticSearchError
from ..evidence import capture_evidence
from ..project import GitProject, ProjectResolutionError
from ..secret_filter import SecretDetectedError
from ..semantic import semantic_search
from ..storage import (
    add_decision,
    decision_search_match,
    get_conflict_peers,
    get_decision,
    get_decision_evidence,
    search_decisions,
)
from .context_budget import fit_context
from .database import _read_database, _write_database
from .review import _checkout, _decision_result
from .schemas import DecisionResult, GetRequest, SearchRequest, SearchResult, StoreRequest, StoreResult


def register_decision_tools(
    server: MCPServer,
    worktree: Path,
    project: GitProject,
    database_path: Path,
    *,
    create_parent: bool,
    check_binding: Callable[[], None],
) -> None:
    @server.tool(annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=False,
    ))
    def memory_store(request: StoreRequest) -> StoreResult:
        """Save a decision or return an exact active match's ID in this worktree's project."""
        check_binding()
        if not request.title.strip() or not request.body.strip():
            raise ToolError("Decision title and body must contain text.")
        evidence = None
        if request.evidence_paths:
            try:
                evidence = capture_evidence(worktree, [Path(path) for path in request.evidence_paths])
            except SecretDetectedError as error:
                raise ToolError(str(error)) from None
            except (OSError, ProjectResolutionError, ValueError) as error:
                raise ToolError("Source evidence could not be captured inside the worktree.") from error
        try:
            with _write_database(database_path, create_parent=create_parent) as connection:
                project_id = register_git_project(connection, project)
                decision_id = add_decision(
                    connection,
                    project_id=project_id,
                    title=request.title,
                    body=request.body,
                    evidence=evidence,
                    decision_key=request.decision_key,
                    decision_value=request.decision_value,
                )
        except (SecretDetectedError, ValueError) as error:
            raise ToolError(str(error)) from None
        except (OSError, sqlite3.Error) as error:
            raise ToolError("Could not save the decision to the memory database.") from error
        return StoreResult(decision_id=decision_id)

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def memory_get(request: GetRequest) -> DecisionResult:
        """Read a decision by ID. Conflicts and stale evidence return review metadata."""
        check_binding()
        try:
            with _read_database(database_path) as connection:
                project_id = find_git_project_id(connection, project) if connection is not None else None
                if connection is None or project_id is None:
                    raise ToolError("Decision not found.")
                row = get_decision(connection, project_id, request.decision_id)
                if row is None:
                    raise ToolError("Decision not found.")
                evidence = get_decision_evidence(connection, project_id, request.decision_id)
                peers = get_conflict_peers(connection, project_id, request.decision_id)
        except (OSError, sqlite3.Error) as error:
            raise ToolError("Could not read the memory database.") from error
        return _decision_result(
            row, evidence, _checkout(worktree) if evidence or peers else None, peers=peers,
            body_limit=4096,
        )

    @server.tool(annotations=ToolAnnotations(
        read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False,
    ))
    def memory_search(request: SearchRequest) -> SearchResult:
        """Search active decisions within a byte budget. Semantic and hybrid ranking may cache vectors locally."""
        check_binding()
        try:
            with _read_database(database_path) as connection:
                project_id = find_git_project_id(connection, project) if connection is not None else None
                if connection is None or project_id is None:
                    return SearchResult(decisions=[])
                if request.mode == "hybrid" and connection.execute("PRAGMA user_version").fetchone()[0] < 1:
                    raise ToolError("The FTS5 index is missing. Run 'agentmemory search' on this database first.")
                if request.mode == "lexical":
                    matches = [
                        decision_search_match(connection, project_id, row)
                        for row in search_decisions(
                            connection, project_id=project_id, query=request.query, limit=request.limit
                        )
                    ]
            if request.mode != "lexical":
                matches = semantic_search(
                    database_path, project_id, request.query, request.limit,
                    hybrid=request.mode == "hybrid",
                )
        except (ValueError, SemanticSearchError) as error:
            raise ToolError(str(error)) from error
        except (OSError, sqlite3.Error) as error:
            raise ToolError("Could not search the memory database.") from error
        checkout = _checkout(worktree) if any(evidence or peers for _, evidence, peers in matches) else None
        result = SearchResult(decisions=[
            _decision_result(row, evidence, checkout, peers=peers, body_limit=512)
            for row, evidence, peers in matches
        ])
        return fit_context(result, request.byte_budget)
