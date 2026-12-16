"""Local server lifecycle for user-authorized discovery."""

import sqlite3
from threading import Event, Lock, Thread

from ..git_intelligence import service
from ..git_intelligence.local import local_changes
from ..git_intelligence.reader import ScanError
from ..git_intelligence.scan import options
from ..project import ProjectResolutionError


class Discovery:
    def __init__(self, memory):
        self.memory = memory
        self.guard = Lock()
        self.cancel = Event()
        self.running = False
        self.notice = ""
        if not isinstance(memory.scope, str) and memory.database.is_file():
            try:
                info = service.status(memory)
                if info["state"] == "stale" and info["config"]["auto"]:
                    self.start(info["config"])
            except (ValueError, sqlite3.Error, OSError, ProjectResolutionError):
                self.notice = "Could not check scan settings."

    def start(self, config):
        with self.guard:
            if self.running:
                raise ScanError("Scan already running.")
            self.running = True
            self.notice = ""
            self.cancel.clear()
        Thread(target=self._worker, args=(config,), daemon=True).start()
        return dict(state="scanning")

    def _worker(self, config):
        try:
            service.scan(self.memory, cancel=self.cancel, **config)
            self.notice = "Scan complete."
        except ScanError as error:
            self.notice = str(error)
        except Exception:
            self.notice = "Scan failed. Check Git access, the database and scan limits."
        finally:
            self.running = False

    def handle(self, path, fields=None):
        if fields is None and path == "/api/git":
            if self.running:
                return dict(state="scanning")
            return dict(service.report(self.memory), notice=self.notice)
        if not isinstance(fields, dict):
            raise ValueError
        if path == "/api/git/analysis":
            if "budget" in fields and (type(fields["budget"]) is not int or not 1024 <= fields["budget"] <= 32768):
                raise ValueError
            if fields.get("mode") == "architecture":
                from ..git_intelligence.architecture.service import analyze as analyze_architecture
                if not set(fields) <= {"mode", "package", "budget"}:
                    raise ValueError
                return analyze_architecture(
                    self.memory, package=fields.get("package", ""), budget=fields.get("budget")
                )
            from ..git_intelligence.preflight.service import analyze
            return analyze(self.memory, **fields)
        if path == "/api/git/evidence":
            from ..git_intelligence.decision_links.service import change
            return change(self.memory, **fields)
        if path == "/api/git/checkpoint":
            from .session_changes import checkpoint_changes
            return checkpoint_changes(self.memory, fields)
        if path == "/api/git/compare" and not fields:
            from ..git_intelligence.comparison import compare
            return compare(self.memory)
        if path == "/api/git/lineage" and set(fields) == {"path"} and isinstance(fields["path"], str) and fields["path"]:
            data = service.report(self.memory, file=fields["path"])
            if "lineage" not in data:
                raise ValueError("Refresh the current scan.")
            return {k: data[k] for k in ("lineage", "complete", "created", "stop") if k in data}
        if path == "/api/git/cancel" and not fields:
            self.cancel.set()
            return dict(state="cancelling")
        if path == "/api/git/scan":
            return self.start(options(**fields))
        if path == "/api/git/local":
            return local_changes(self.memory, options(**fields))
        if path == "/api/git/review":
            return service.review(self.memory, **fields)
        if path == "/api/git/clear" and fields == {"confirm": "clear"} and not self.running:
            self.notice = ""
            return service.clear(self.memory)
        raise ValueError
