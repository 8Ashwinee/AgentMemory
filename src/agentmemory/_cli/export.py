import sqlite3
from pathlib import Path

import typer

from ..exporters import Format, renderer, write_export
from ..secret_filter import SecretDetectedError
from ..storage import decision_search_match, list_search_documents
from .context import DatabaseOption, ProjectOption, _read_checkout, decision_review
from .plugins import project_key
from ..plugins.registry import export_renderer
from .recall import _memory


def export(
    output: Path = typer.Option(..., "--output", help="New local file to create."),
    output_format: Format | None = typer.Option(None, "--format", help="Built-in format. Defaults to Markdown."),
    plugin: Path | None = typer.Option(None, "--plugin", help="Local TOML export template."),
    installed: str | None = typer.Option(None, "--installed", help="Enabled project export plugin."),
    db: DatabaseOption = None,
    project: ProjectOption = None,
):
    """Export current project decisions, omitting archived records and those needing review."""
    try:
        if installed is not None and (plugin is not None or output_format is not None):
            raise ValueError("Choose one of --format, --plugin or --installed.")
        render = (export_renderer(project_key(db, project), installed)
                  if installed is not None else renderer(output_format, plugin))
        with _memory(db, project) as (connection, project_id):
            documents = list_search_documents(connection, project_id, archived=False)
            matches = [
                decision_search_match(connection, project_id, {"id": key, "title": title, "body": body})
                for key, title, body in documents
            ]
        checkout = _read_checkout() if any(evidence or peers for _, evidence, peers in matches) else None
        eligible = (
            record for record, evidence, peers in matches if not decision_review(checkout, evidence, peers)
        )
        count = write_export(output, eligible, render)
    except SecretDetectedError:
        typer.echo("Potential secret detected. Export cancelled.", err=True)
        raise typer.Exit(1) from None
    except FileExistsError:
        typer.echo("Output already exists. Choose a new path.", err=True)
        raise typer.Exit(1) from None
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(2) from error
    except (OSError, sqlite3.Error):
        typer.echo("Could not read the plugin or write the export.", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"Exported {count} decisions. Skipped {len(documents) - count} needing review.")
    if not count:
        typer.echo("No file created.")
