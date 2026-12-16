from packaging.utils import canonicalize_name
from .models import identifier
from .patterns import patterns


def metadata(doc, dependencies):
    settings = doc.get("tool", {}).get("uv", {})
    config = settings.get("workspace")
    rules = None
    if config is not None:
        rules = patterns(config.get("members")) + ["!" + v for v in patterns(config.get("exclude", []))]
    sources = {canonicalize_name(k): v for k, v in settings.get("sources", {}).items()}
    refs = []
    for dep in dependencies:
        key = canonicalize_name(dep)
        source = sources.get(key)
        if source is not None and (not isinstance(source, dict) or source.get("workspace") is not True):
            continue
        refs.append([key, "dependencies", source is not None])
    name = identifier(doc.get("project", {}).get("name"))
    return dict(name=canonicalize_name(name), manager="uv", refs=refs, rules=rules)
