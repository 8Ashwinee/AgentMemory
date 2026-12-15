import json
import sqlite3
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.evidence import DecisionEvidence
from agentmemory.storage import add_decision, archive_decision, initialize_storage


@pytest.fixture
def export_args(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    db = tmp_path / "memory.db"
    with closing(sqlite3.connect(db)) as connection, connection:
        initialize_storage(connection)
        add_decision(connection, project_id="one", title="Yerel hafıza", body="Keep $title\nlocal.")
        add_decision(connection, project_id="two", title="Private", body="Other project")
        for choice in ("red", "green"):
            add_decision(connection, project_id="one", title=choice, body="Conflict",
                         decision_key="color", decision_value=choice)
        add_decision(connection, project_id="one", title="Stale", body="Needs review",
                     evidence=DecisionEvidence("a" * 40, ()))
        archived = add_decision(connection, project_id="one", title="Old", body="Archived")
        archive_decision(connection, project_id="one", decision_id=archived)
    return ["export", "--db", str(db), "--project", "one", "--output", "report.txt"]


def test_scoped_jsonl_and_existing_destination(export_args, tmp_path):
    output = tmp_path / "report.txt"
    runner = CliRunner()
    result = runner.invoke(app, [*export_args, "--format", "jsonl"])
    assert result.exit_code == 0, result.output
    assert "Skipped 3" in result.output
    original = output.read_bytes()
    assert json.loads(original) == {"id": 1, "title": "Yerel hafıza", "body": "Keep $title\nlocal."}
    assert runner.invoke(app, export_args).exit_code == 1
    assert output.read_bytes() == original


def test_markdown_and_explicit_plugin(export_args, tmp_path):
    plugin = tmp_path / "report.toml"
    plugin.write_text('version = 1\ntemplate = "$id / $title / $body"', encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(app, export_args)
    assert result.exit_code == 0, result.output
    assert (tmp_path / "report.txt").read_text(encoding="utf-8").startswith("## Decision 1 — Yerel hafıza")
    result = runner.invoke(app, [*export_args[:-1], "custom.txt", "--plugin", str(plugin)])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "custom.txt").read_bytes().decode() == "1 / Yerel hafıza / Keep $title\nlocal.\n"


@pytest.mark.parametrize("spec", [
    'version = 2\ntemplate = "$title"',
    'version = 1\ntemplate = "$environment"',
    'version = 1\ntemplate = "$body"\ncommand = "unexpected"',
    'version = 1\ntemplate = "$"',
    "broken",
])
def test_invalid_plugins_fail_before_writing(export_args, tmp_path, spec):
    plugin = tmp_path / "bad.toml"
    plugin.write_text(spec, encoding="utf-8")
    result = CliRunner().invoke(app, [*export_args, "--plugin", str(plugin)])
    assert result.exit_code == 2
    assert not (tmp_path / "report.txt").exists()


def test_secret_in_legacy_record_cancels_whole_export(export_args, tmp_path):
    secret = "api_key=synthetic-test-value-42"
    with closing(sqlite3.connect(tmp_path / "memory.db")) as connection, connection:
        connection.execute("INSERT INTO decisions(project_id,title,body) VALUES ('one','Legacy',?)", (secret,))
    result = CliRunner().invoke(app, export_args)
    assert result.exit_code == 1 and secret not in result.output
    assert not (tmp_path / "report.txt").exists()
    assert not list(tmp_path.glob(".agentmemory-*"))
