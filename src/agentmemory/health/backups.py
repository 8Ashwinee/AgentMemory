from time import time

from ..dashboard.backups import _directory, _snapshots
from ..dashboard.schedule import status


def backup_check(memory):
    policy = status(memory)
    snapshots = _snapshots(_directory(memory))
    latest = snapshots[0]["created"] if snapshots else None
    state, message = "healthy", "Automatic backups are on schedule."
    if not policy["hours"]:
        state, message = "info", "Automatic backups are off."
    elif policy["state"] == "failed":
        state, message = "critical", "Automatic backup failed. Check disk space and permissions."
    elif policy["state"] == "rotation_failed":
        state, message = "warning", "Older automatic copies could not be removed."
    elif policy["state"] == "empty":
        state, message = "info", "Backups are waiting for project records."
    elif not any(s["id"].startswith("auto-") for s in snapshots):
        state, message = "warning", "No automatic backup is available."
    elif policy["due"] is not None and policy["due"] + 60 < time():
        state, message = "warning", "Automatic backup is overdue."
    if latest is None:
        message += " No project snapshot found."
    return dict(code="backups", severity=state, message=message, latest=latest, due=policy["due"],
                count=len(snapshots), examples=[])
