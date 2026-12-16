# RC4 release checks

[RC4 publication evidence and limitations](PROJECT_STATUS.md#rc4-release)

Use [the publishing runbook](publishing.md) for the exact commands. Keep the branch at the same main commit throughout promotion.

- [x] Review the diff for credentials, databases and temporary captures. Check version 0.1.0rc4, lockfile, release notes and dashboard assets.
- [x] Run the full suite with optional Chromium and semantic checks. Reproduce the [preflight benchmark](preflight-benchmark.md). Check omitted critical evidence at 8,192 bytes.
- [x] Verify an RC3 database refresh, revision links, independent restore, isolated clients and a stale decision.
- [x] After merge, validate one pair on Windows, Linux and macOS with channel rc. Compare SHA-256 values, inspect package contents and review the audit.
- [x] Verify a live Codex handoff and both read-only reports in a disposable project. Track other live clients separately.
- [x] Rehearse on TestPyPI. Create the GitHub pre-release from the validated files. Confirm tag, release notes, manifests and both files. Publish the same pair to PyPI.
- [x] Verify a new installation directly from PyPI. Only then update the public README badge and quick start. Record run IDs, platform results and any host limitations.

The post-release [benchmark](preflight-benchmark.md) reproduced 11 of 11 expected facts and zero unexpected facts across eight scenarios at 8,192 bytes per call. The eight responses totaled 19,816 UTF-8 bytes. Results apply to these fixtures.
