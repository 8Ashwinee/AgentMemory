from test_dashboard_browser import browser_page as browser_page
from test_git_discovery import git


def test_package_graph_history_and_changes(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "package.json").write_text('{"name":"web","workspaces":["ui"],"dependencies":{"ui":"workspace:*"}}')
    (tmp_path / "ui").mkdir()
    (tmp_path / "ui/package.json").write_text('{"name":"ui"}')
    git(tmp_path, "add", "package.json", "ui")
    git(tmp_path, "commit", "-qm", "Add UI")
    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Packages")', timeout=40000)
    graph = page.locator(".packagePanel svg")
    graph.wait_for()
    for width in (1280, 900):
        page.set_viewport_size({"width": width, "height": 810})
        box = graph.bounding_box()
        assert box and box["width"] > 400
        assert abs(box["height"] - box["width"] * 214 / 800) < 1, box
    page.set_viewport_size({"width": 1280, "height": 810})
    page.locator(".packagePanel button").first.focus()
    page.keyboard.press("Enter")
    assert "ui/package.json" in page.inner_text(".packagePanel")
    page.click('button:text-is("Changes")')
    page.wait_for_selector("text=Run two distinct scans", timeout=20000)
    (tmp_path / "ui/file.py").write_bytes(b"pass")
    git(tmp_path, "add", "ui")
    git(tmp_path, "commit", "-qm", "Extend UI")
    page.click('button:text-is("Refresh scan")')
    page.wait_for_selector(".gitRow", timeout=40000)
    page.click("#theme")
    page.set_viewport_size({"width":375,"height":810})
    page.click('button:text-is("Changes")')
    page.wait_for_selector(".gitDelta:has-text('ui/file.py')", timeout=20000)
    page.click('button:text-is("Packages")')
    assert graph.is_hidden()
    assert page.locator(".packagePanel button").first.is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click('button:text-is("Code map")')
    page.get_by_label("All packages").select_option("ui")
    page.locator(".gitRow:has-text('file.py')").first.click()
    page.wait_for_selector("#detail .gitDelta:has-text('Created')", timeout=20000)
