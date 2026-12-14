"""Verify AgentMemory through fresh Codex threads without starting model turns."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from codex_stdio import CodexStdio, app_server


def command(args: list[str], cwd: Path) -> str:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        args, cwd=cwd, env=env,
        check=True, capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    return result.stdout.strip()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def configure(project: Path, database: Path) -> None:
    output = command([
        sys.executable, "-c", "from agentmemory.cli import app; app()",
        "setup", "--client", "codex", "--worktree", str(project), "--db", str(database),
    ], project)
    require("[PASS] MCP stdio" in output, "Setup did not verify the MCP server.")


def start_thread(client: CodexStdio, project: Path) -> str:
    return client.request("thread/start", cwd=str(project), ephemeral=True)["thread"]["id"]


def tool(client: CodexStdio, thread: str, name: str, **request) -> dict:
    return client.request(
        "mcpServer/tool/call", threadId=thread, server="agentmemory", tool=name, arguments={"request": request},
    )


def content(result: dict) -> dict:
    require(not result.get("isError") and isinstance(result.get("structuredContent"), dict), str(result))
    return result["structuredContent"]


def verify_handoff(executable: str, workspace: Path) -> None:
    primary = workspace / "project origin"
    clone = workspace / "independent clone"
    database = workspace / "memory.sqlite3"
    isolated_settings = workspace / "codex-settings"
    primary.mkdir()
    isolated_settings.mkdir()
    command(["git", "init", "--quiet"], primary)
    evidence = primary / "storage.txt"
    evidence.write_text("Use SQLite for local decision storage.\n", encoding="utf-8")
    command(["git", "add", "storage.txt"], primary)
    command([
        "git", "-c", "user.name=AgentMemory Check", "-c", "user.email=check@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks",
        "commit", "--quiet", "-m", "Add the synthetic evidence fixture",
    ], primary)
    command(["git", "clone", "--quiet", str(primary), str(clone)], workspace)
    started = perf_counter()
    configure(primary, database)
    configure(clone, database)
    config = (
        'model_provider = "agentmemory_fixture"\n'
        '[model_providers.agentmemory_fixture]\n'
        'name = "Local test configuration"\n'
        'base_url = "http://127.0.0.1:1/v1"\n'
        'wire_api = "responses"\n'
    )
    for project in (primary, clone):
        config += f'\n[projects.{json.dumps(str(project), ensure_ascii=False)}]\ntrust_level = "trusted"\n'
    (isolated_settings / "config.toml").write_text(config, encoding="utf-8")
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("OPENAI_", "CODEX_", "GIT_"))
    }
    env["CODEX_HOME"] = str(isolated_settings)
    with app_server(executable, primary, env) as client:
        thread = start_thread(client, primary)
        decision = content(tool(
            client, thread, "memory_store", title="Use SQLite", body="Keep decisions local.",
            evidence_paths=["storage.txt"],
        ))["decision_id"]
        session = content(tool(
            client, thread, "session_checkpoint", request_key="preview-demo",
            objective="Validate local storage", completed=["Chose SQLite"], remaining=["Run tests"],
            decision_ids=[decision],
        ))["session_id"]

    with app_server(executable, primary, env) as client:
        thread = start_thread(client, primary)
        saved = content(tool(client, thread, "memory_get", decision_id=decision))
        require(saved["status"] == "available" and saved["title"] == "Use SQLite", "Decision did not survive restart.")
        matches = content(tool(client, thread, "memory_search", query="SQLite"))["decisions"]
        require([item["decision_id"] for item in matches] == [decision], "Search did not return the saved decision.")
        resumed = content(tool(client, thread, "session_resume", session_id=session))
        require(resumed["checkpoint"]["remaining"] == ["Run tests"], "Checkpoint did not survive restart.")
        require(resumed["decisions"][0]["decision_id"] == decision, "Checkpoint lost its linked decision.")
        print(f"Fresh Codex process recovered the decision and checkpoint in {perf_counter() - started:.1f}s.", flush=True)
        evidence.write_text("Use a different storage design.\n", encoding="utf-8")
        stale = content(tool(client, thread, "memory_get", decision_id=decision))
        require(stale["status"] == "needs_review" and stale.get("body") is None, "Changed evidence exposed stale content.")

    with app_server(executable, clone, env) as client:
        thread = start_thread(client, clone)
        require(tool(client, thread, "memory_get", decision_id=decision).get("isError"), "Clone read the original decision.")
        require(tool(client, thread, "session_resume", session_id=session).get("isError"), "Clone resumed the original checkpoint.")
        matches = content(tool(client, thread, "memory_search", query="SQLite"))["decisions"]
        require(not matches, "Clone search exposed the original decision.")
    print("Changed evidence and independent clone isolation passed. No model turns were started.")


def main() -> None:
    executable = shutil.which("codex")
    if executable is None:
        raise RuntimeError("Install a local Codex CLI with app-server MCP tool calls.")
    print(command([executable, "--version"], Path.cwd()), flush=True)
    with TemporaryDirectory(prefix="agentmemory-codex-handoff-") as directory:
        verify_handoff(executable, Path(directory).resolve())


if __name__ == "__main__":
    main()
