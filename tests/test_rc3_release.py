import importlib
from pathlib import Path

import pytest
import yaml


@pytest.mark.parametrize("version,channel,ok", [
    ("0.1.0rc3", "stable", False), ("0.1.0rc3", "rc", True), ("0.1.0", "stable", True),
    ("0.1.0", "rc", False), ("0.1.0rc0", "rc", False), ("0.1.0", "preview", False),
    ("0.1.0+dev", "stable", False),
])
def test_channel(monkeypatch, version, channel, ok):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    gate = importlib.import_module("release_gate")
    monkeypatch.setattr(gate, "VERSION", version)
    monkeypatch.setenv("RELEASE_CHANNEL", channel)
    if ok:
        assert gate.validate_channel() == channel
    else:
        with pytest.raises(ValueError):
            gate.validate_channel()


def test_workflows_default_to_preview():
    root = Path(__file__).resolve().parents[1] / ".github/workflows"
    if not root.exists():
        pytest.skip("Distribution does not contain repository workflows")
    for name in ("publish-pypi", "publish-testpypi", "release-validation"):
        config = yaml.load((root / (name + ".yml")).read_text(encoding="utf8"), Loader=yaml.BaseLoader)
        channel = config["on"]["workflow_dispatch"]["inputs"]["channel"]
        assert channel["default"] == "rc" and channel["options"] == ["rc", "stable"]
        assert config["env"]["RELEASE_CHANNEL"] == "${{ inputs.channel }}"
