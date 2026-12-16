import hashlib
import importlib
import io
from pathlib import Path

import pytest


@pytest.fixture
def gate(monkeypatch):
    monkeypatch.delenv("RELEASE_CHANNEL", raising=False)
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    monkeypatch.setenv("GITHUB_SHA", "a" * 40)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    module = importlib.import_module("release_gate")
    monkeypatch.setattr(module, "VERSION", "0.1.0rc3")
    return module


@pytest.fixture
def pair(gate, tmp_path, monkeypatch):
    for filename in gate.FILES:
        (tmp_path / filename).write_bytes(filename.encode())
    monkeypatch.setattr(gate, "inspect_artifact", lambda p: hashlib.sha256(p.read_bytes()).hexdigest())
    gate.manifest(tmp_path, create=True)
    return tmp_path


@pytest.mark.parametrize("field,invalid", [
    ("path", ".github/workflows/ci.yml"), ("event", "pull_request"), ("head_branch", "feature"),
    ("head_repository", {"full_name": "someone/AgentMemory"}), ("head_sha", "b" * 40),
    ("conclusion", "failure"),
])
def test_bind_run_to_exact_candidate(gate, monkeypatch, field, invalid):
    run = dict(path=".github/workflows/release-validation.yml", event="workflow_dispatch",
               head_branch="main", head_repository={"full_name": gate.REPO},
               head_sha="a" * 40, conclusion="success")
    monkeypatch.setattr(gate, "request_json", lambda *args, **kwargs: run)
    gate.check_run("123")
    with pytest.raises(ValueError):
        gate.check_run("123", "publish-testpypi.yml")
    run[field] = invalid
    with pytest.raises(ValueError):
        gate.check_run("123")


def test_manifest_rejects_extra_or_changed_package(gate, pair):
    extra = pair / "old.whl"
    extra.touch()
    with pytest.raises(ValueError):
        gate.manifest(pair)
    extra.unlink()
    (pair / gate.FILES[0]).write_bytes(b"wrong")
    with pytest.raises(ValueError):
        gate.manifest(pair)


def test_index_checks_actual_bytes_and_yanks(gate, pair, monkeypatch):
    entries = [dict(filename=name, yanked=False, digests={"sha256": digest},
                    url="https://test-files.pythonhosted.org/" + name)
               for name, digest in gate.digests(pair).items()]
    monkeypatch.setattr(gate, "request_json", lambda url: {"urls": entries})
    monkeypatch.setattr(gate.urllib.request, "urlopen",
                        lambda url, timeout: io.BytesIO(url.split("/")[-1].encode()))
    gate.verify_index(pair, "testpypi")
    entries[0]["yanked"] = True
    with pytest.raises(ValueError):
        gate.verify_index(pair, "testpypi")
    entries[0]["yanked"] = False
    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"wrong"))
    with pytest.raises(ValueError):
        gate.verify_index(pair, "testpypi")


def test_release_tag_and_assets(gate, pair, monkeypatch):
    tag = {"type": "commit", "sha": "a" * 40}
    release = dict(prerelease=True, draft=False, assets=[
        dict(name=p.name, browser_download_url=p.name) for p in pair.iterdir()])
    monkeypatch.setattr(gate, "request_json", lambda url, github: {"object": tag} if "/git/" in url else release)
    monkeypatch.setattr(gate.urllib.request, "urlopen", lambda url, timeout: (pair / url).open("rb"))
    gate.check_release(pair)
    monkeypatch.setenv("RELEASE_CHANNEL", "stable")
    with monkeypatch.context() as patch:
        patch.setattr(gate, "VERSION", "0.1.0")
        with pytest.raises(ValueError):
            gate.check_release(pair)
        release["prerelease"] = False
        gate.check_release(pair)
        release["prerelease"] = True
    monkeypatch.setenv("RELEASE_CHANNEL", "rc")
    tag["sha"] = "b" * 40
    with pytest.raises(ValueError):
        gate.check_release(pair)
    tag["sha"] = "a" * 40
    release["draft"] = True
    with pytest.raises(ValueError):
        gate.check_release(pair)
    release["draft"] = False
    release["assets"].pop()
    with pytest.raises(ValueError):
        gate.check_release(pair)
