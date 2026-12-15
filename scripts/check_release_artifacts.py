"""Install and smoke-test the built wheel and source archive outside the checkout."""

import argparse
import hashlib
import os
import shutil
import subprocess
import tarfile
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile


MCP_PROBE = """
import asyncio
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path

import agentmemory
from mcp import Client, StdioServerParameters

assert Path(agentmemory.__file__).is_relative_to(sys.prefix), agentmemory.__file__

async def verify():
    parameters = StdioServerParameters(
        command=sys.argv[1], args=["--worktree", str(Path.cwd()), "--db", os.environ["AGENTMEMORY_DB"]],
        cwd=Path.cwd(),
    )
    async with Client(parameters, read_timeout_seconds=20) as client:
        tools = {item.name for item in (await client.list_tools()).tools}
        assert tools == {"memory_store", "memory_get", "memory_search", "session_checkpoint", "session_resume", "error_store", "error_search"}, tools

        async def call(tool, **request):
            result = await client.call_tool(tool, {"request": request})
            assert not result.is_error and result.structured_content is not None, result
            return result.structured_content

        decision = await call("memory_get", decision_id=1)
        assert decision["title"] == "Preview SQLite" and decision["status"] == "available", decision
        assert decision["body"] == "Keep package test memory local.", decision
        matches = await call("memory_search", query="SQLite")
        assert [item["decision_id"] for item in matches["decisions"]] == [1], matches
        await call("error_store", error="Database busy", solution="Close the second writer")
        errors = await call("error_search", query="busy")
        assert errors["errors"][0]["solution"] == "Close the second writer", errors
        receipt = await call("session_checkpoint", request_key="preview-artifact", objective="Verify installed package",
                             remaining=["Review release evidence"], decision_ids=[1])
        resumed = await call("session_resume", checkpoint_id=receipt["checkpoint_id"])
        assert resumed["checkpoint"]["remaining"] == ["Review release evidence"], resumed
        assert [item["decision_id"] for item in resumed["decisions"]] == [1], resumed
        print(f"{platform.system()} {platform.release()}, Python {platform.python_version()}, "
              f"AgentMemory {version('agentmemory-local')}, MCP {version('mcp')}, protocol {client.protocol_version}")

asyncio.run(verify())
"""


def run(args: list[str | Path], cwd: Path, env: dict[str, str]) -> str:
    result = subprocess.run(
        args, cwd=cwd, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if result.returncode:
        raise RuntimeError(f"{args[0]} exited with {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def inspect_artifact(artifact: Path) -> str:
    if artifact.suffix == ".whl":
        with ZipFile(artifact) as archive:
            names = archive.namelist()
    else:
        with tarfile.open(artifact, "r:gz") as archive:
            names = archive.getnames()

    paths = [PurePosixPath(name) for name in names]
    for path in paths:
        if (
            path.is_absolute() or ".." in path.parts
            or set(path.parts) & {".git", ".codex", ".venv", "__pycache__"}
            or path.name in {".env", ".mcp.json", "auth.json"}
            or path.suffix in {".db", ".sqlite", ".sqlite3", ".onnx"}
        ):
            raise RuntimeError(f"Unexpected path inside {artifact.name}: {path}")
    if not any(path.parts[-3:] == ("agentmemory", "_mcp", "stdio_probe.py") for path in paths):
        raise RuntimeError(f"Windows MCP diagnostics are missing from {artifact.name}.")
    with artifact.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check_install(uv: str, artifact: Path, python: str) -> None:
    print(f"Checking {artifact.name} (SHA-256 {inspect_artifact(artifact)})", flush=True)
    with TemporaryDirectory(prefix="agentmemory-release-") as directory:
        root = Path(directory)
        project = root / "synthetic project"
        project.mkdir()
        environment = root / "venv"
        database = root / "memory.sqlite3"
        env = {
            key: value for key, value in os.environ.items()
            if not key.startswith("GIT_") and key not in {"PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"}
        }
        env.update(AGENTMEMORY_DB=str(database), PYTHONIOENCODING="utf-8")
        run([uv, "venv", "--python", python, environment], project, env)
        programs = environment / ("Scripts" if os.name == "nt" else "bin")
        suffix = ".exe" if os.name == "nt" else ""
        interpreter = programs / f"python{suffix}"
        cli = programs / f"agentmemory{suffix}"
        server = programs / f"agentmemory-mcp{suffix}"
        run([uv, "pip", "install", "--python", interpreter, artifact], project, env)
        run([uv, "pip", "check", "--python", interpreter], project, env)
        run(["git", "init", "--quiet"], project, env)
        run(["git", "-c", "user.name=AgentMemory Check", "-c", "user.email=check@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks", "commit", "-qm", "Package test",
             "--allow-empty"], project, env)
        run([cli, "--help"], project, env)
        run([server, "--help"], project, env)
        doctor = run([cli, "doctor", "--mcp"], project, env)
        assert "[PASS] MCP stdio" in doctor and "7 required tools" in doctor and not database.exists(), doctor
        saved = run([cli, "add", "--title", "Preview SQLite", "--body", "Keep package test memory local."], project, env)
        assert saved == "Saved decision 1", saved
        retrieved = run([cli, "get", "--id", "1"], project, env)
        assert "Preview SQLite" in retrieved and "Keep package test memory local." in retrieved, retrieved
        print(run([interpreter, "-c", MCP_PROBE, server], project, env), flush=True)
        print("PASS: both entry points, CLI add/get, doctor, MCP get/search and checkpoint/resume", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--python", default="3.12", help="Python interpreter version for each clean environment.")
    args = parser.parse_args()
    uv = shutil.which("uv")
    if not uv:
        parser.error("uv is required on PATH.")
    if args.wheel.suffix != ".whl" or not args.source.name.endswith(".tar.gz"):
        parser.error("Specify a .whl followed by a .tar.gz source archive.")
    for artifact in (args.wheel, args.source):
        check_install(uv, artifact.resolve(strict=True), args.python)


if __name__ == "__main__":
    main()
