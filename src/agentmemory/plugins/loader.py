"""Validate TOML before storing it and again before use."""

import re
import tomllib
from pathlib import Path
from string import Template

from ..secret_filter import reject_secrets

MAX_PLUGIN_BYTES = 16384
NAME = re.compile(r"[a-z][a-z0-9-]{0,63}")


def read_file(path: Path) -> bytes:
    if path.suffix.lower() != ".toml" or not path.is_file():
        raise ValueError("Choose a local TOML plugin file.")
    with path.open("rb") as stream:
        return stream.read(MAX_PLUGIN_BYTES + 1)


def _text(value, limit=256):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or not value.isprintable():
        raise ValueError("Expected non-empty printable plugin text.")
    reject_secrets(value)


def _check_rule(rule):
    if not isinstance(rule, dict) or set(rule) != {"field", "operator", "value", "severity", "message"}:
        raise ValueError("Provide field, operator, value, severity and message.")
    field, operator, value = rule["field"], rule["operator"], rule["value"]
    _text(rule["message"])
    if rule["severity"] not in ("info", "warning"):
        raise ValueError("Use info or warning severity.")
    if field in ("has_evidence", "has_key") and operator == "equals" and type(value) is bool:
        return
    if field in ("age_days", "body_length") and operator == "gt" and type(value) is int and value >= 0:
        return
    if field in ("title", "body") and operator == "contains":
        _text(value)
        return
    raise ValueError("Unsupported field, operator or value type.")


def parse(data: bytes) -> dict:
    if len(data) > MAX_PLUGIN_BYTES:
        raise ValueError("Plugins must be at most 16 KiB.")
    try:
        spec = tomllib.loads(data.decode("utf-8"))
    except (RecursionError, ValueError):
        raise ValueError("Invalid UTF-8 TOML plugin.") from None
    if type(spec.get("version")) is not int:
        raise ValueError("Expected an integer plugin version.")
    if spec["version"] == 1 and set(spec) == {"version", "template"}:
        spec["type"] = "export"
    elif spec["version"] == 2:
        _text(spec.get("name"), 64)
        if not NAME.fullmatch(spec["name"]):
            raise ValueError("Use a lowercase plugin name with letters, digits and hyphens.")
        _text(spec.get("description"))
        kind = spec.get("type")
        if kind not in ("health-rule", "export"):
            raise ValueError("Expected health-rule or export.")
        payload = "rule" if kind == "health-rule" else "template"
        if set(spec) != {"version", "type", "description", "name", payload}:
            raise ValueError("Unexpected or missing plugin fields.")
        if payload == "rule":
            _check_rule(spec["rule"])
            return spec
    else:
        raise ValueError("Unsupported plugin version or fields.")
    if not isinstance(spec["template"], str):
        raise ValueError("Expected a text template.")
    reject_secrets(spec["template"])
    template = Template(spec["template"])
    if spec["version"] == 2 and sum(1 for _ in template.pattern.finditer(template.template)) > 32:
        raise ValueError("Use at most 32 substitutions per record.")
    names = template.get_identifiers()
    if not template.is_valid() or not names or not set(names) <= {"id", "title", "body"}:
        raise ValueError("Use $id, $title or $body. Escape dollar signs with $$.")
    return spec


def template_renderer(spec):
    if spec["type"] != "export":
        raise ValueError("Select an export plugin.")
    return Template(spec["template"]).substitute
