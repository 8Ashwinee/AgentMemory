"""Local decision export formats and versioned, data-only template plugins."""

import json
import os
import re
import tomllib
from collections.abc import Callable, Iterable
from enum import Enum
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory
from textwrap import indent

from .secret_filter import reject_secrets


class Format(str, Enum):
    markdown = "markdown"
    jsonl = "jsonl"


Record = dict[str, int | str]
Renderer = Callable[[Record], str]
MAX_PLUGIN_BYTES = 16384


def _markdown(record: Record) -> str:
    title = " ".join(str(record["title"]).split())
    title = re.sub(r"([^\w\s])", r"\\\1", title)
    body = indent(str(record["body"]), "    ")
    return f"## Decision {record['id']} — {title}\n\n{body}\n"


def _jsonl(record: Record) -> str:
    return json.dumps(record, ensure_ascii=False)


def _template(path: Path) -> Renderer:
    if not path.is_file() or path.suffix.lower() != ".toml":
        raise ValueError("Choose a local TOML plugin file.")
    with path.open("rb") as stream:
        data = stream.read(MAX_PLUGIN_BYTES + 1)
    if len(data) > MAX_PLUGIN_BYTES:
        raise ValueError("Export plugins must be at most 16 KiB.")
    try:
        spec = tomllib.loads(data.decode("utf-8"))
    except (UnicodeError, tomllib.TOMLDecodeError, RecursionError):
        raise ValueError("Invalid UTF-8 TOML plugin.") from None
    if set(spec) != {"version", "template"} or type(spec["version"]) is not int or spec["version"] != 1:
        raise ValueError("Expected only version = 1 and a template.")
    if not isinstance(spec["template"], str):
        raise ValueError("Expected a text template.")
    template = Template(spec["template"])
    names = template.get_identifiers()
    if not template.is_valid() or not names or not set(names) <= {"id", "title", "body"}:
        raise ValueError("Use $id, $title or $body in the template. Escape dollar signs with $$.")
    return template.substitute


def renderer(output_format: Format | None, plugin: Path | None) -> Renderer:
    if plugin is not None:
        if output_format is not None:
            raise ValueError("Choose either --format or --plugin.")
        return _template(plugin)
    return _jsonl if output_format == Format.jsonl else _markdown


def export_lines(records: Iterable[Record], render: Renderer) -> Iterable[str]:
    for record in records:
        reject_secrets(str(record["title"]), str(record["body"]))
        yield render(record) + "\n"


def write_export(destination: Path, records: Iterable[Record], render: Renderer) -> int:
    """Publish a complete UTF-8 snapshot without replacing an existing destination."""
    count = 0
    with TemporaryDirectory(dir=destination.parent, prefix=".agentmemory-") as staging:
        draft = Path(staging) / "export"
        draft.touch(mode=0o600, exist_ok=False)
        with draft.open("w", encoding="utf-8", newline="\n") as stream:
            for line in export_lines(records, render):
                stream.write(line)
                count += 1
        if count:
            os.link(draft, destination)
    return count
