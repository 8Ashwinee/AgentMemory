# Stable release checklist

[0.1.0 evidence and installation limitations](PROJECT_STATUS.md#stable-release-010). Reset these checks before any subsequent release.

Use `stable` for 0.1.0 and `rc` for prereleases. A stable release requires a new version, a new commit and a newly validated pair. Stop after any error.

## RC4 readiness review

- [x] [RC4 evidence](PROJECT_STATUS.md#rc4-release) covers a Windows Codex handoff, clone isolation, an RC3 database refresh and independent restore.
- [x] Review [public feedback](https://github.com/emirhannavdar/AgentMemory/discussions) and open regressions. Record reproduction steps, affected versions and disposition. No independent RC4 feedback was available at publication.
- [x] On the final build, repeat the upgrade and restore with disposable data. Compare decisions, history and checkpoints, then check changed evidence and clone isolation. Block promotion on data loss, disclosure or broken recovery.
- [x] Document live client coverage. Keep Claude Code and Cursor marked unverified until authenticated handoffs pass. Limit support claims to tested clients.

## Before validation

- [x] Resolve release blockers and record any client limitations. Verify a live Codex handoff across sessions, decision isolation and a backup round trip on disposable data.
- [x] Set the project version to `0.1.0`, refresh uv.lock, review classifiers, update the README installation example, package description, changelog and RELEASE_NOTES.md. Remove preview-only claims where supported by evidence.
- [x] Check dependency audit, package contents and clean installs. Review the diff, merge after green core CI and keep main fixed. Confirm both trusted publishers and protected environments per the [runbook](publishing.md).
- [x] Run from a checkout of that final main revision. Set `RELEASE_CHANNEL=stable` for local gate checks. The dispatchers default to rc, so explicitly select stable at every step.

## Validate and rehearse

```powershell
gh workflow run release-validation.yml --ref main -f channel=stable
gh run list --workflow release-validation.yml --limit 3
$validation = Read-Host "Stable validation ID"
gh run watch $validation --exit-status
if ($LASTEXITCODE) { throw "Validation failed" }
$sha = gh run view $validation --json headSha --jq .headSha
$folder = "dist/validated-$validation"
gh run download $validation --name validated-pair --dir $folder
if ($LASTEXITCODE -or (Get-Content "$folder/COMMIT" -Raw).Trim() -ne $sha) { throw "Check artifact" }
$env:RELEASE_CHANNEL = "stable"
uv run --no-project --python 3.12 python scripts/release_gate.py $folder
if ($LASTEXITCODE) { throw "Check pair" }
gh workflow run publish-testpypi.yml --ref main -f channel=stable -f validation_run=$validation
gh run list --workflow publish-testpypi.yml --limit 3
$testRun = Read-Host "Stable TestPyPI ID"
gh run watch $testRun --exit-status
if ($LASTEXITCODE) { throw "Rehearsal failed" }
```

## Publish once

- [x] Confirm Windows, Linux and macOS logs, matching commit and SHA-256 values, successful TestPyPI installation and approved release notes.
- [x] Create a public, final GitHub release with the verified assets. Check the tag, download links and release type before dispatching PyPI.

```powershell
gh release create v0.1.0 --target $sha --title "AgentMemory v0.1.0" --notes-file "$folder/RELEASE_NOTES.md" "$folder/agentmemory_local-0.1.0-py3-none-any.whl" "$folder/agentmemory_local-0.1.0.tar.gz" "$folder/SHA256SUMS"
if ($LASTEXITCODE) { throw "Check GitHub release" }
gh workflow run publish-pypi.yml --ref main -f channel=stable -f validation_run=$validation -f test_run=$testRun
gh run list --workflow publish-pypi.yml --limit 3
Remove-Item Env:RELEASE_CHANNEL
```

- [x] Verify the production download hashes and a fresh `python -m pip install agentmemory-local==0.1.0` followed by `agentmemory doctor --mcp`. Record run URLs, hashes and host evidence. If uploaded bytes must change, issue a new version.
