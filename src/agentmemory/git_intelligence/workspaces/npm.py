from .models import identifier
from .patterns import patterns


def metadata(doc, spaces):
    refs = []
    for group in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        for dep, spec in doc.get(group, {}).items():
            if identifier(dep) and isinstance(spec, str):
                if spec.startswith(("file:", "link:", "npm:", "git", "http")):
                    continue
                refs.append([dep, group, spec.startswith("workspace:")])
    return dict(name=identifier(doc.get("name")), manager="npm", refs=refs,
                rules=patterns(spaces) if "workspaces" in doc else None)
