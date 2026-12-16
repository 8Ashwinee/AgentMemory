import typer

from ..git_intelligence.session_changes import session_changes
from .context import DatabaseOption
from .git import Json, run

session = typer.Typer(help="Inspect a saved Git handoff.")


@session.command()
def changes(db: DatabaseOption = None, checkpoint_id: str | None = None,
            session_id: str | None = None, limit: int = 20, as_json: Json = False):
    """Compare HEAD with one checkpoint or the latest checkpoint of a session."""
    if bool(checkpoint_id) == bool(session_id):
        raise typer.BadParameter("Choose exactly one checkpoint ID or session ID.")
    run(db, as_json, lambda m: session_changes(
        m, checkpoint_id=checkpoint_id, session_id=session_id, limit=limit))
