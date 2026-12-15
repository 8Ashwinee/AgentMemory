import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


class ProjectResolutionError(Exception):
    """Git could not resolve a project for the current working directory."""


@dataclass(frozen=True)
class GitProject:
    common_dir: str
    device: str
    inode: str


def git_environment():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_NO_REPLACE_OBJECTS"] = "1"
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_ALLOW_PROTOCOL"] = ""
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def run_git(directory: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    """Run a local Git query without repository overrides from the environment."""
    env = git_environment()
    try:
        return subprocess.run(
            ["git", *args],
            cwd=directory,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
            check=False,
        )
    except FileNotFoundError as error:
        raise ProjectResolutionError(
            "Git is unavailable. Use --project to set a project ID."
        ) from error
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ProjectResolutionError("Could not resolve the Git project.") from error


def resolve_git_project(directory: Path) -> GitProject:
    """Resolve identity using Git metadata shared by the linked worktrees."""
    result = run_git(
        directory, "rev-parse", "--is-inside-work-tree", "--path-format=absolute", "--git-common-dir"
    )
    inside_worktree, _, common_dir_output = result.stdout.partition(b"\n")
    if result.returncode != 0 or inside_worktree.rstrip(b"\r") != b"true":
        raise ProjectResolutionError(
            "Could not resolve a Git worktree here. Run inside a worktree or use --project."
        )

    common_dir_path = Path(os.fsdecode(common_dir_output.removesuffix(b"\n")))
    if not common_dir_path.is_absolute():
        raise ProjectResolutionError("Git did not return an absolute shared directory.")
    try:
        common_dir = common_dir_path.resolve(strict=True)
        metadata = common_dir.stat()
    except (OSError, RuntimeError, ValueError) as error:
        raise ProjectResolutionError("Could not resolve the shared Git directory.") from error

    return GitProject(os.path.normcase(str(common_dir)), str(metadata.st_dev), str(metadata.st_ino))


def default_database_path() -> Path:
    if sys.platform == "win32":
        app_data = os.environ.get("LOCALAPPDATA")
        base = Path(app_data) if app_data else Path.home() / "AppData" / "Local"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        xdg_data = Path(os.environ.get("XDG_DATA_HOME", ""))
        base = xdg_data if xdg_data.is_absolute() else Path.home() / ".local" / "share"
    return base / "agentmemory" / "memory.sqlite3"
