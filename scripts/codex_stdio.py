"""Minimal client for direct tool calls through a disposable Codex app server."""

import json
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from itertools import count
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import monotonic


class CodexStdio:
    def __init__(self, process: subprocess.Popen[str]) -> None:
        self.process = process
        self.messages: Queue[str | None] = Queue()
        self.ids = count(1)
        self.reader = Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self) -> None:
        assert self.process.stdout is not None
        try:
            for line in self.process.stdout:
                self.messages.put(line)
        finally:
            self.messages.put(None)

    def send(self, message: dict) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        self.process.stdin.flush()

    def request(self, method: str, **params) -> dict:
        request_id = next(self.ids)
        self.send({"id": request_id, "method": method, "params": params})
        deadline = monotonic() + 45
        while (remaining := deadline - monotonic()) > 0:
            try:
                line = self.messages.get(timeout=remaining)
            except Empty:
                break
            if line is None:
                raise RuntimeError(f"Codex app server closed during {method}.")
            message = json.loads(line)
            if "method" in message:
                if "id" in message:
                    raise RuntimeError(f"Unexpected Codex approval request: {message['method']}.")
                continue
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message["result"]
        raise TimeoutError(f"Codex app server timed out during {method}.")


@contextmanager
def app_server(executable: str, repository: Path, env: dict[str, str]) -> Iterator[CodexStdio]:
    with subprocess.Popen(
        [executable, "app-server", "--listen", "stdio://"],
        cwd=repository, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
    ) as process:
        client = CodexStdio(process)
        try:
            client.request(
                "initialize",
                clientInfo={"name": "agentmemory-preview-check", "version": "1"},
                capabilities={"experimentalApi": True},
            )
            client.send({"method": "initialized"})
            yield client
        finally:
            if process.stdin is not None:
                with suppress(BrokenPipeError):
                    process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            client.reader.join(timeout=5)
