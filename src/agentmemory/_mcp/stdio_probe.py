"""A read-only MCP probe using ordinary subprocess pipes on Windows."""

import json
import subprocess
import sys
from pathlib import Path
from queue import Queue
from threading import Thread

from mcp.types import InitializeResult, ListToolsResult


_VERSION = "2025-11-25"


def probe_legacy_stdio(worktree: Path, database: Path) -> tuple[str, set[str]]:
    # subprocess.PIPE avoids asyncio's Windows named-pipe creation and preserves stdio framing.
    with subprocess.Popen(
        [sys.executable, "-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(database)],
        cwd=worktree, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as process:
        assert process.stdin is not None and process.stdout is not None
        responses: Queue[bytes] = Queue()

        def read_responses() -> None:
            for _ in range(2):
                responses.put(process.stdout.readline(256 * 1024))

        reader = Thread(target=read_responses, daemon=True)
        reader.start()

        def send(method: str, **fields) -> None:
            message = {"jsonrpc": "2.0", "method": method, **fields}
            process.stdin.write(json.dumps(message).encode("utf-8") + b"\n")
            process.stdin.flush()

        def result(request_id: int) -> dict:
            line = responses.get(timeout=10)
            if not line.endswith(b"\n"):
                raise RuntimeError("The MCP subprocess did not return a complete response.")
            message = json.loads(line)
            if message.get("jsonrpc") != "2.0" or message.get("id") != request_id or "error" in message:
                raise RuntimeError("The MCP subprocess returned an unexpected response.")
            return message["result"]

        try:
            send("initialize", id=1, params={
                "protocolVersion": _VERSION,
                "capabilities": {},
                "clientInfo": {"name": "AgentMemory doctor", "version": "1"},
            })
            initialized = InitializeResult.model_validate(result(1))
            if initialized.protocol_version != _VERSION:
                raise RuntimeError("The MCP server selected an unsupported protocol version.")
            send("notifications/initialized")
            send("tools/list", id=2)
            tools = ListToolsResult.model_validate(result(2))
            return initialized.protocol_version, {tool.name for tool in tools.tools}
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
            reader.join(timeout=2)
