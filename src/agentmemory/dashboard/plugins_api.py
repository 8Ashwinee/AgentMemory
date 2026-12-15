from ..plugins.registry import change, export_renderer, installed
from ..preferences import scope_key


def plugins_api(memory, fields=None):
    memory.check_binding()
    scope = scope_key(memory.database, memory.scope)
    if fields is None:
        return installed(scope)
    if not isinstance(fields, dict):
        raise ValueError
    action = fields.get("action")
    if action == "install" and set(fields) == {"action", "toml"} and isinstance(fields["toml"], str):
        change(scope, action, data=fields["toml"].encode("utf-8"))
    elif action == "remove" and set(fields) == {"action", "name", "confirm"} and fields["confirm"] is True:
        change(scope, action, fields["name"])
    elif set(fields) == {"action", "name"} and action in ("enable", "disable"):
        change(scope, action, fields["name"])
    elif set(fields) == {"action", "name"} and action == "export":
        return memory.export(None, custom=export_renderer(scope, fields["name"]))
    else:
        raise ValueError("Invalid plugin action.")
    return installed(scope)
