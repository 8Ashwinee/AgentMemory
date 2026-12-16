"""Keep public instructions aligned when main moves to an unpublished version."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_public_installation_examples_match_the_readme_badge():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    badge = re.search(r"badge/PyPI-([0-9.]+(?:rc\d+)?)-", readme)
    assert badge
    version = badge[1]
    assert f"/releases/tag/v{version})" in readme
    for name in ("README.md", "docs/agent-setup.md", "docs/redis-walkthrough.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        pins = re.findall(r"agentmemory-local==([\w.]+)", text)
        assert set(pins) == {version}, name
        if name != "docs/redis-walkthrough.md":
            assert f"https://pypi.org/project/agentmemory-local/{version}/" in text


def test_readme_local_links_exist():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for link in re.findall(r"\]\(([^)]+)\)", readme):
        target = link.partition("#")[0]
        if target and "://" not in target:
            assert (ROOT / target).exists(), link
