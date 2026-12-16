"""Only sanitized package identifiers and relationship types leave a parser."""
import re
from dataclasses import dataclass
from ..reader import safe


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", value):
        return ""
    return value if safe(value.lstrip("@")) and ".." not in value else ""


@dataclass(frozen=True)
class Package:
    root: str
    path: str
    name: str
    ecosystem: str
    workspace: str
    manager: str
    references: tuple
