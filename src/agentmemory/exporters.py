"""Local decision export formats and versioned, data-only template plugins."""

import json
import os
import re
from collections.abc import Callable, Iterable
from enum import Enum
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import indent

from .plugins.loader import parse, read_file, template_renderer
from .secret_filter import reject_secrets


class Format(str, Enum):
    markdown = "markdown"
    jsonl = "jsonl"


Record = dict[str, int | str]
Renderer = Callable[[Record], str]


def _markdown(record: Record) -> str:
    title = " ".join(str(record["title"]).split())
    title = re.sub(r"([^\w\s])", r"\\\1", title)
    body = indent(str(record["body"]), "    ")
    return f"## Decision {record['id']} — {title}\n\n{body}\n"


def _jsonl(record: Record) -> str:
    return json.dumps(record, ensure_ascii=False)


def renderer(output_format: Format | None, plugin: Path | None) -> Renderer:
    if plugin is not None:
        if output_format is not None:
            raise ValueError("Choose either --format or --plugin.")
        return template_renderer(parse(read_file(plugin)))
    return _jsonl if output_format == Format.jsonl else _markdown


def export_lines(records: Iterable[Record], render: Renderer) -> Iterable[str]:
    for record in records:
        reject_secrets(str(record["title"]), str(record["body"]))
        output = render(record)
        reject_secrets(output)
        yield output + "\n"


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
