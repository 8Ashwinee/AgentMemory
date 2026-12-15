"""Exercise the offline shell and asset allowlist without a browser dependency."""

import re
from pathlib import Path

from agentmemory.dashboard import server


def test_dashboard_dependencies_are_local_and_explicit():
    directory = Path(server.__file__).parent
    assets = server.ASSETS
    content = (directory / "index.html").read_text(encoding="utf-8")
    assert "<dialog" in content
    assert "onclick=" not in content
    urls = set(re.findall(r'(?:src|href)="([^"]+)"', content))
    for name, mime in assets.values():
        path = directory / name
        assert path.is_file()
        if mime == "text/css":
            urls.update(re.findall(r'(?:@import |url\()"([^"]+)"', path.read_text(encoding="utf-8")))
    assert {"/" + url for url in urls} == set(assets) - {"/"}
    assert (directory / "Inter-OFL.txt").is_file()
    assert all(Path(name).suffix in {".woff2", ".css", ".js", ".svg", ".html"} for name, _ in assets.values())
