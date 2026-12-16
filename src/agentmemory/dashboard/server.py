import json
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ..database.backup import DatabaseCopyError
from ..exporters import Format
from ..error_memory import ErrorConflict
from ..health.analyzer import analyze
from .plugins_api import plugins_api
from ..project import ProjectResolutionError
from ..preferences import SettingsConflict, save_preferences, scope_key
from ..secret_filter import SecretDetectedError
from ..storage import RevisionConflictError
from ..usage import usage_report
from .backups import restore_snapshot, storage_info
from .data import Dashboard
from .discovery import Discovery
from ..git_intelligence.reader import ScanError
from .agents import agent_summary, probe
from .schedule import configure, run_due, status


ASSETS = {
    "/discovery.js": ("discovery.js", "text/javascript"),
    "/session-changes.js": ("session-changes.js", "text/javascript"),
    "/git-comparison.js": ("git-comparison.js", "text/javascript"),
    "/file-history.js": ("file-history.js", "text/javascript"),
    "/package-graph.js": ("package-graph.js", "text/javascript"),
    "/packages.js": ("packages.js", "text/javascript"),
    "/findings.js": ("findings.js", "text/javascript"),
    "/git-analysis.js": ("git-analysis.js", "text/javascript"),
    "/architecture.js": ("architecture.js", "text/javascript"),
    "/git-decisions.js": ("git-decisions.js", "text/javascript"),
    "/preflight.js": ("preflight.js", "text/javascript"),
    "/git-analysis.css": ("git-analysis.css", "text/css"),
    "/discovery.css": ("discovery.css", "text/css"),
    "/agents.js": ("agents.js", "text/javascript"),
    "/agents.css": ("agents.css", "text/css"),
    "/inter.woff2": ("inter.woff2", "font/woff2"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
    "/theme.js": ("theme.js", "text/javascript"),
    "/icons.js": ("icons.js", "text/javascript"),
    "/modal.js": ("modal.js", "text/javascript"),
    "/navigation.js": ("navigation.js", "text/javascript"),
    "/records.js": ("records.js", "text/javascript"),
    "/palette.js": ("palette.js", "text/javascript"),
    "/handoff.js": ("handoff.js", "text/javascript"),
    "/activity.js": ("activity.js", "text/javascript"),
    "/workspace.css": ("workspace.css", "text/css"),
    "/overview.js": ("overview.js", "text/javascript"),
    "/tokens.css": ("tokens.css", "text/css"),
    "/shell.css": ("shell.css", "text/css"),
    "/overview.css": ("overview.css", "text/css"),
    "/records.css": ("records.css", "text/css"),
    "/components.css": ("components.css", "text/css"),
    "/": ("index.html", "text/html"),
    "/dashboard.css": ("dashboard.css", "text/css"),
    "/dashboard.js": ("dashboard.js", "text/javascript"),
    "/details.js": ("details.js", "text/javascript"),
    "/recall.js": ("recall.js", "text/javascript"),
    "/backups.js": ("backups.js", "text/javascript"),
    "/usage.js": ("usage.js", "text/javascript"),
    "/settings.js": ("settings.js", "text/javascript"),
    "/health.js": ("health.js", "text/javascript"),
    "/plugins.js": ("plugins.js", "text/javascript"),
}


class LocalServer(ThreadingHTTPServer):
    # A browser can open several connections at once for local UI modules.
    request_queue_size = 32

    def __init__(self, dashboard: Dashboard, port: int):
        self.dashboard = dashboard
        self.token = secrets.token_urlsafe(32)
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.discovery = Discovery(dashboard)


class Handler(BaseHTTPRequestHandler):
    server: LocalServer

    def _storage(self, *, create=False):
        memory = self.server.dashboard
        data = storage_info(memory, create=create)
        try:
            data["schedule"] = status(memory)
        except (OSError, sqlite3.Error):
            # Keep manual backup and recovery available if the schedule file is damaged.
            data["schedule"] = None
        self._send(200, data)

    def log_message(self, *args):
        pass

    def _send(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def _handle(self):
        if self.headers.get("Host") != self.server.host:
            return self._send(403, "Invalid host.")
        if self.command == "GET" and self.path in ASSETS:
            filename, mime = ASSETS[self.path]
            return self._send(200, Path(__file__).with_name(filename).read_bytes(), mime)
        token = self.headers.get("X-AgentMemory", "").encode()
        if not secrets.compare_digest(token, self.server.token.encode()):
            return self._send(403, "Open the current link printed by the dashboard command.")
        try:
            if self.command == "GET":
                if self.path == "/api/git":
                    return self._send(200, self.server.discovery.handle(self.path))
                if self.path == "/api/agents":
                    return self._send(200, agent_summary(self.server.dashboard))
                if self.path == "/api/health":
                    return self._send(200, analyze(self.server.dashboard))
                if self.path == "/api/plugins":
                    return self._send(200, plugins_api(self.server.dashboard))
                if self.path == "/api/settings":
                    memory = self.server.dashboard
                    settings = memory.settings()
                    try:
                        schedule = status(memory)
                    except (OSError, sqlite3.Error):
                        schedule = None
                    return self._send(200, dict(settings=settings.model_dump(), schedule=schedule))
                if self.path == "/api/usage":
                    memory = self.server.dashboard
                    memory.check_binding()
                    return self._send(200, usage_report(memory.database, memory.scope))
                if self.path == "/api/storage":
                    return self._storage()
                if self.path == "/api/memory":
                    return self._send(200, self.server.dashboard.read())
                if self.path.startswith("/api/export/"):
                    output_format = Format(self.path.removeprefix("/api/export/"))
                    return self._send(200, self.server.dashboard.export(output_format))
                if self.path.startswith("/api/similar/"):
                    decision = int(self.path.removeprefix("/api/similar/"))
                    if decision > 0:
                        return self._send(200, self.server.dashboard.read(similar_id=decision))
                if self.path.startswith("/api/history/"):
                    decision = int(self.path.removeprefix("/api/history/"))
                    if decision > 0:
                        return self._send(200, self.server.dashboard.read(decision))
                return self._send(404, "Unknown resource.")
            size = int(self.headers.get("Content-Length", "0"))
            if self.headers.get("Origin") != f"http://{self.server.host}":
                # Windows can reset the socket before the client sees 403 if the body is unread.
                if 0 < size <= 131072:
                    self.connection.settimeout(1)
                    self.rfile.read(size)
                return self._send(403, "Invalid origin.")
            if not 0 < size <= 131072 or self.headers.get_content_type() != "application/json":
                return self._send(400, "Invalid request.")
            fields = json.loads(self.rfile.read(size))
            if self.path.startswith("/api/git/") and isinstance(fields, dict):
                return self._send(200, self.server.discovery.handle(self.path, fields))
            if self.path == "/api/agents/check" and fields == {}:
                return self._send(200, probe(self.server.dashboard))
            if self.path == "/api/plugins" and isinstance(fields, dict):
                return self._send(200, plugins_api(self.server.dashboard, fields))
            if self.path == "/api/settings":
                memory = self.server.dashboard
                memory.check_binding()
                saved = save_preferences(scope_key(memory.database, memory.scope), fields)
                return self._send(200, saved.model_dump())
            if self.path == "/api/backups" and fields == {}:
                return self._storage(create=True)
            if self.path == "/api/backups/schedule" and isinstance(fields, dict) and set(fields) == {"hours"}:
                configure(self.server.dashboard, fields["hours"])
                if fields["hours"]:
                    run_due(self.server.dashboard)
                return self._storage()
            if self.path == "/api/backups/restore" and isinstance(fields, dict) and set(fields) == {"id"}:
                return self._send(200, restore_snapshot(self.server.dashboard, fields["id"]))
            if self.path == "/api/related-errors" and isinstance(fields, dict):
                matches = self.server.dashboard.related_errors(fields["query"], fields.get("exclude_id"))
                return self._send(200, matches)
            if not isinstance(fields, dict) or self.path not in (
                "/api/add", "/api/update", "/api/archive", "/api/restore", "/api/resolve", "/api/error",
                "/api/error-update", "/api/error-delete",
            ):
                return self._send(400, "Invalid request.")
            result = self.server.dashboard.write(self.path[5:], fields)
            return self._send(200, result)
        except ScanError as error:
            self._send(400, str(error))
        except SettingsConflict:
            self._send(409, "Settings changed in another window. Reopen settings before saving.")
        except (DatabaseCopyError, ErrorConflict) as error:
            self._send(409, str(error))
        except SecretDetectedError:
            if self.path.startswith("/api/export/"):
                return self._send(400, "Potential credentials detected. Export cancelled.")
            self._send(400, "Remove potential credentials before saving.")
        except RevisionConflictError:
            if self.path == "/api/resolve":
                return self._send(409, "Conflict changed. Refresh and compare the decisions again.")
            self._send(409, "This decision changed. Copy your draft, refresh and reopen the decision.")
        except ProjectResolutionError:
            self._send(409, "Worktree unavailable or changed. Restart the dashboard.")
        except (KeyError, TypeError, ValueError, OverflowError, LookupError, RecursionError):
            self._send(400, "Check the record and try again.")
        except (OSError, sqlite3.Error):
            self._send(503, "Cannot access local memory. Check the database and retry.")
