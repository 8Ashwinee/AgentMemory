import typer

from ._cli.backup import backup, restore
from ._cli.decisions import add, get, history, update
from ._cli.doctor import doctor
from ._cli.lifecycle import archive, purge, unarchive
from ._cli.search import conflicts, search, semantic_setup
from ._cli.setup import setup

app = typer.Typer()


@app.callback()
def main() -> None:
    """Manage local project memory."""


for command in (
    add, get, update, history, archive, unarchive, purge,
    backup, restore, conflicts, semantic_setup, search, doctor, setup,
):
    app.command()(command)
