import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from .project import ProjectResolutionError, run_git
from .secret_filter import SecretDetectedError, reject_credential_path

MAX_EVIDENCE_BYTES = 4 * 1024 * 1024
MAX_EVIDENCE_FILES = 8
GIT_COMMIT_PATTERN = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


@dataclass(frozen=True)
class DecisionEvidence:
    commit: str
    files: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class GitCheckout:
    root: Path
    commit: str


def current_checkout(directory: Path) -> GitCheckout:
    root_result = run_git(directory, "rev-parse", "--show-toplevel")
    head = run_git(directory, "rev-parse", "--verify", "HEAD^{commit}")
    commit = head.stdout.decode("ascii", errors="replace").strip()
    if root_result.returncode or head.returncode or not GIT_COMMIT_PATTERN.fullmatch(commit):
        raise ProjectResolutionError("Evidence requires a Git worktree with a commit.")
    root = Path(os.fsdecode(root_result.stdout.removesuffix(b"\n").removesuffix(b"\r")))
    try:
        if not root.is_absolute():
            raise ValueError("Git did not return an absolute worktree root.")
        return GitCheckout(root.resolve(strict=True), commit)
    except (OSError, RuntimeError, ValueError) as error:
        raise ProjectResolutionError("Could not resolve the evidence worktree.") from error


def _fingerprint(root: Path, relative_path: Path) -> str:
    if (
        relative_path.anchor
        or not relative_path.parts
        or any(part.casefold() in {"..", ".git"} or ":" in part for part in relative_path.parts)
    ):
        raise ValueError("Evidence paths must identify files inside the worktree.")

    path = root / relative_path
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root) or resolved != path:
        raise ValueError("Evidence paths must stay inside the worktree and avoid symlinks.")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_EVIDENCE_BYTES:
        raise ValueError("Evidence must be a regular file of at most 4 MiB.")

    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as source:
        opened = os.fstat(source.fileno())
        if not stat.S_ISREG(opened.st_mode) or not os.path.samestat(before, opened):
            raise ValueError("Evidence file changed while being opened.")
        data = source.read(MAX_EVIDENCE_BYTES + 1)
        after = os.fstat(source.fileno())
    if (
        len(data) > MAX_EVIDENCE_BYTES
        or (opened.st_size, opened.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
        or path.resolve(strict=True) != resolved
        or not os.path.samestat(opened, path.stat())
    ):
        raise ValueError("Evidence file changed while being read.")
    return hashlib.sha256(data).hexdigest()


def capture_evidence(directory: Path, paths: list[Path]) -> DecisionEvidence:
    if len(paths) > MAX_EVIDENCE_FILES:
        raise ValueError(f"Use at most {MAX_EVIDENCE_FILES} source files.")
    checkout = current_checkout(directory)
    files = {}
    for path in paths:
        try:
            reject_credential_path(path)
            if path.anchor or ".." in path.parts:
                raise ValueError("Pass a relative evidence path without parent traversal.")
            relative_path = (directory.resolve() / path).relative_to(checkout.root)
            reject_credential_path(relative_path)
            files[relative_path.as_posix()] = _fingerprint(checkout.root, relative_path)
        except SecretDetectedError:
            raise
        except (OSError, RuntimeError, ValueError) as error:
            raise ValueError(f"Cannot capture evidence from {str(path)!r}.") from error
    return DecisionEvidence(checkout.commit, tuple(files.items()))


def review_reasons(checkout: GitCheckout, evidence: DecisionEvidence) -> list[str]:
    reasons = []
    if not GIT_COMMIT_PATTERN.fullmatch(evidence.commit):
        reasons.append("Recorded commit could not be verified.")
    elif evidence.commit != checkout.commit:
        ancestry = run_git(
            checkout.root, "merge-base", "--is-ancestor", evidence.commit, checkout.commit
        )
        if ancestry.returncode == 1:
            reasons.append("Recorded commit is outside the current Git history.")
        elif ancestry.returncode != 0:
            reasons.append("Recorded commit could not be verified.")

    for path, expected_hash in evidence.files:
        try:
            digest = _fingerprint(checkout.root, Path(path))
        except FileNotFoundError:
            reasons.append(f"Source file missing: {path!r}.")
        except (OSError, RuntimeError, ValueError):
            reasons.append(f"Source file could not be verified: {path!r}.")
        else:
            if digest != expected_hash:
                reasons.append(f"Source file changed: {path!r}.")
    return reasons
