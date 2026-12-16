"""Accept a bounded YAML mapping and extract only its packages list."""
import yaml
from .patterns import patterns


def config(text):
    if len(text) > 65536:
        raise ValueError
    depth = 0
    try:
        for n, event in enumerate(yaml.parse(text, Loader=yaml.SafeLoader)):
            if n > 4000 or getattr(event, "anchor", None) or getattr(event, "tag", None):
                raise ValueError
            if isinstance(event, yaml.events.CollectionStartEvent):
                depth += 1
            elif isinstance(event, yaml.events.CollectionEndEvent):
                depth -= 1
            if depth > 16:
                raise ValueError
        doc = yaml.safe_load(text)
        if not isinstance(doc, dict):
            raise ValueError
        return {"_workspace": {"rules": patterns(doc.get("packages", ["**"])), "manager": "pnpm"}}
    except (yaml.YAMLError, OverflowError) as exc:
        raise ValueError from exc
