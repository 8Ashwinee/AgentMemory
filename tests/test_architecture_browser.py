from test_dashboard_browser import browser_page as browser_page
from test_git_discovery import commit


def test_architecture_dashboard_desktop_and_mobile(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "package.json").write_text(
        '{"name":"root","workspaces":["apps/*","libs/*"]}', encoding="utf-8"
    )
    (tmp_path / "apps/web").mkdir(parents=True)
    (tmp_path / "apps/web/package.json").write_text(
        '{"name":"web","main":"index.js","dependencies":{"ui":"workspace:*"}}', encoding="utf-8"
    )
    (tmp_path / "apps/web/index.js").write_text("export const web = 1;\n", encoding="utf-8")
    (tmp_path / "libs/ui").mkdir(parents=True)
    (tmp_path / "libs/ui/package.json").write_text('{"name":"ui"}', encoding="utf-8")
    (tmp_path / "a.py").write_text("import b\nimport ghost_mod\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("import a\n", encoding="utf-8")
    commit(tmp_path, "feat: architecture browser fixture")

    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)

    graph = page.locator(".archGraph svg")
    graph.wait_for(timeout=20000)
    box = graph.bounding_box()
    assert box and box["width"] > 400

    text = page.inner_text(".archSurface")
    assert "a.py → b.py → a.py" in text
    assert "ghost_mod" in text

    # Expand cycle edges and filter by package via keyboard/select.
    page.click('summary:has-text("Cycle edges")')
    assert "a.py → b.py" in page.inner_text(".archCycles")
    pkg_select = page.get_by_label("Architecture package")
    pkg_select.select_option("apps/web")
    page.wait_for_selector('.archSurface :text("apps/web/index.js")', timeout=15000)

    # Light theme + narrow mobile viewport must hide the SVG and keep lists overflow-free.
    page.click("#theme")
    page.set_viewport_size({"width": 375, "height": 810})
    pkg_select.select_option("")
    page.wait_for_selector('.archSurface :text("a.py → b.py → a.py")', timeout=15000)
    assert page.locator(".archGraph").is_hidden()
    assert page.locator(".archCycles").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
