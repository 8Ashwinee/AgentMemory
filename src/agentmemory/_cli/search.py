import sqlite3
from contextlib import closing
from itertools import groupby

import typer

from ..conflicts import active_positions, conflict_reason, normalize_key
from ..project import default_database_path
from ..embedding_model import SemanticSearchError, download_model
from ..semantic import semantic_search
from ..storage import SearchMatch, decision_search_match, get_decision_evidence, initialize_storage, search_decisions
from .context import (
    DatabaseOption,
    DecisionKeyOption,
    ProjectOption,
    _existing_project_id,
    _project_scope,
    _read_checkout,
    _review,
)


def _search_with_evidence(
    connection: sqlite3.Connection, project_id: str, query: str, limit: int, *, archived: bool
) -> list[SearchMatch]:
    return [
        decision_search_match(connection, project_id, decision, archived=archived)
        for decision in search_decisions(
            connection, project_id=project_id, query=query, limit=limit, archived=archived
        )
    ]


def conflicts(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    key: DecisionKeyOption = None,
) -> None:
    """List conflicting decision values for the current checkout."""
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=ro"
    try:
        key = normalize_key(key) if key is not None else None
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            connection.execute("BEGIN")
            project_id = _existing_project_id(connection, scope)
            entries = [
                (decision_id, position, get_decision_evidence(connection, project_id, decision_id))
                for decision_id, position in active_positions(connection, project_id, key)
            ]
    except LookupError:
        entries = []
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except sqlite3.Error as error:
        typer.echo("Could not read decision conflicts.", err=True)
        raise typer.Exit(code=1) from error

    checkout = _read_checkout() if any(evidence is not None for _, _, evidence in entries) else None
    found = False
    for topic, group in groupby(entries, key=lambda entry: entry[1].key):
        eligible = [
            (decision_id, position.value)
            for decision_id, position, evidence in group
            if evidence is None or not _review(checkout, evidence)
        ]
        if len({value for _, value in eligible}) < 2:
            continue
        found = True
        typer.echo(f"Conflicting values for {topic}")
        for decision_id, value in eligible:
            typer.echo(f"  Decision {decision_id}: {value!r}")
    if not found:
        typer.echo("No conflicting decisions.")


def semantic_setup() -> None:
    """Download and verify the optional offline search model."""
    try:
        directory = download_model()
    except SemanticSearchError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"Semantic model ready at {directory}")


def search(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    query: str = typer.Option(..., "--query", help="Words to search for."),
    limit: int = typer.Option(10, "--limit", min=1, max=100, help="Maximum results."),
    archived: bool = typer.Option(False, "--archived", help="Search only archived decisions."),
    semantic: bool = typer.Option(False, "--semantic", help="Rank by meaning using the offline CPU model."),
    hybrid: bool = typer.Option(False, "--hybrid", help="Combine FTS5 and offline semantic rankings."),
) -> None:
    """Search decisions in a project."""
    if semantic and hybrid:
        typer.echo("Choose either --semantic or --hybrid.", err=True)
        raise typer.Exit(code=2)
    scope = _project_scope(project)
    database = (db or default_database_path()).resolve()
    db_uri = database.as_uri()

    try:
        with closing(sqlite3.connect(f"{db_uri}?mode=ro", uri=True)) as connection:
            connection.execute("BEGIN")
            project_id = _existing_project_id(connection, scope)
            needs_index = not semantic and connection.execute("PRAGMA user_version").fetchone()[0] < 1
            if not (needs_index or semantic or hybrid):
                decisions = _search_with_evidence(connection, project_id, query, limit, archived=archived)

        if needs_index:
            with closing(sqlite3.connect(f"{db_uri}?mode=rw", uri=True)) as connection:
                initialize_storage(connection)
                if not hybrid:
                    connection.execute("BEGIN")
                    decisions = _search_with_evidence(connection, project_id, query, limit, archived=archived)
        if semantic or hybrid:
            decisions = semantic_search(
                database, project_id, query, limit, archived=archived, hybrid=hybrid
            )
    except LookupError:
        decisions = []
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except SemanticSearchError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    except (OSError, sqlite3.Error) as error:
        typer.echo("Could not search the memory database.", err=True)
        raise typer.Exit(code=1) from error

    if not decisions:
        typer.echo("No matching decisions.")
        return

    checkout = _read_checkout() if any(evidence is not None or peers for _, evidence, peers in decisions) else None
    for decision, evidence, peers in decisions:
        reasons = _review(checkout, evidence) if evidence is not None else []
        if not reasons:
            conflict = conflict_reason(peers, lambda item: _review(checkout, item))
            if conflict:
                reasons.append(conflict)
        if reasons:
            typer.echo(f"{decision['id']}: Needs review. {' '.join(reasons)}")
            continue
        typer.echo(f"{decision['id']}: {decision['title']}")
        typer.echo(decision["body"])
