"""Verify one release artifact pair across local builds, GitHub Actions and package indexes."""

import argparse
import hashlib
import json
import os
import re
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from check_release_artifacts import inspect_artifact

REPO = "emirhannavdar/AgentMemory"
ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
FILES = (f"agentmemory_local-{VERSION}-py3-none-any.whl", f"agentmemory_local-{VERSION}.tar.gz")
INDEXES = {"testpypi": "test.pypi.org", "pypi": "pypi.org"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_channel():
    channel = os.environ.get("RELEASE_CHANNEL", "rc")
    require(channel in {"rc", "stable"}, "Unknown release channel")
    part = r"(?:0|[1-9][0-9]*)"
    suffix = r"rc[1-9][0-9]*" if channel == "rc" else ""
    require(re.fullmatch(rf"{part}\.{part}\.{part}{suffix}", VERSION),
            "Version does not match the selected release channel")
    return channel


def digests(directory):
    validate_channel()
    packages = {p.name for p in directory.iterdir() if p.name.endswith((".whl", ".tar.gz"))}
    require(packages == set(FILES), "Expected exactly the two candidate files")
    return {name: inspect_artifact(directory / name) for name in FILES}


def manifest(directory, create=False):
    text = "".join(f"{sha}  {name}\n" for name, sha in digests(directory).items())
    path = directory / "SHA256SUMS"
    if create:
        path.write_text(text, encoding="ascii", newline="\n")
    require(path.read_text(encoding="ascii") == text, "Checksum mismatch")
    print(text, end="")


def request_json(url, github=False):
    headers = {"User-Agent": "AgentMemory-release-check"}
    if github:
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def check_run(run_id, workflow="release-validation.yml"):
    require(re.fullmatch("[1-9][0-9]*", run_id), "Use a numeric validation run ID")
    url = f"https://api.github.com/repos/{REPO}/actions/runs/{run_id}"
    run = request_json(url, github=True)
    require(run["path"] == ".github/workflows/" + workflow and
            run["event"] == "workflow_dispatch" and run["conclusion"] == "success" and
            run["head_branch"] == "main" and run["head_repository"]["full_name"] == REPO and
            run["head_sha"] == os.environ["GITHUB_SHA"], "Require successful validation of this main commit")
    require(os.environ["GITHUB_REF"] == "refs/heads/main", "Publish only from main")


def check_release(directory):
    api = f"https://api.github.com/repos/{REPO}"
    tag = "v" + VERSION
    ref = request_json(f"{api}/git/ref/tags/{tag}", github=True)["object"]
    if ref["type"] == "tag":
        ref = request_json(f"{api}/git/tags/{ref['sha']}", github=True)["object"]
    require(ref["type"] == "commit" and ref["sha"] == os.environ["GITHUB_SHA"],
            "Release tag differs from validated commit")
    release = request_json(f"{api}/releases/tags/{tag}", github=True)
    require(release["prerelease"] == (validate_channel() == "rc") and not release["draft"],
            "Public GitHub release must match the selected channel")
    assets = {asset["name"]: asset for asset in release["assets"]}
    for name in (*FILES, "SHA256SUMS"):
        require(name in assets, "Missing GitHub release asset: " + name)
        expected = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        with urllib.request.urlopen(assets[name]["browser_download_url"], timeout=60) as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "Release mismatch: " + name)


def verify_index(directory, index):
    url = f"https://{INDEXES[index]}/pypi/agentmemory-local/{VERSION}/json"
    hashes = digests(directory)
    for attempt in range(12):
        try:
            metadata = request_json(url)
            remote = {file["filename"]: file for file in metadata["urls"]}
            if hashes.keys() <= remote.keys():
                break
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
        if attempt == 11:
            raise ValueError("Published files unavailable")
        time.sleep(10)
    require(set(hashes) == set(remote), "Unexpected files on index")
    for name, expected in hashes.items():
        entry = remote[name]
        require(not entry["yanked"] and entry["digests"]["sha256"] == expected, "Index mismatch: " + name)
        parsed = urllib.parse.urlsplit(entry["url"])
        require(parsed.scheme == "https" and parsed.hostname in ("test-files.pythonhosted.org", "files.pythonhosted.org"),
                "Unexpected download origin")
        with urllib.request.urlopen(entry["url"], timeout=60) as stream:
            content = stream.read((directory / name).stat().st_size + 1)
        require(hashlib.sha256(content).hexdigest() == expected, "Download mismatch: " + name)
        # The verified download is byte-identical. Keep the authoritative pair intact.


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--create", action="store_true")
    parser.add_argument("--run")
    parser.add_argument("--test-run")
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--index", choices=INDEXES)
    args = parser.parse_args()
    if args.run is not None:
        check_run(args.run)
        require((args.directory / "COMMIT").read_text().strip() == os.environ["GITHUB_SHA"], "Commit mismatch")
    if args.test_run is not None:
        check_run(args.test_run, "publish-testpypi.yml")
    manifest(args.directory, args.create)
    if args.release:
        check_release(args.directory)
    if args.index:
        verify_index(args.directory, args.index)
        manifest(args.directory)
