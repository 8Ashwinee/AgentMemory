from test_dashboard_browser import browser_page as browser_page
from test_git_discovery import commit


def test_git_review_surfaces(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "auth.py").write_text("pass")
    (tmp_path / "test_auth.py").write_text("import auth")
    oid = commit(tmp_path, "feat: isolate users")
    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Start onboarding")', timeout=40000)
    page.wait_for_selector('button:text-is("Copy report")', timeout=30000)
    page.click('.discovery button:text-is("Decisions")')
    page.click('summary:text-is("Manage evidence")')
    page.get_by_label("Commit hash").fill(oid)
    page.click('button:text-is("Add or reconfirm")')
    page.wait_for_selector('.analysisRows :text("Commits")')
    page.click('button:text-is("Hotspots")')
    page.wait_for_selector('.analysisRows :text("fix commits")')
    page.click("#theme")
    page.set_viewport_size({"width": 375, "height": 810})
    page.click('button:text-is("Pre-change Review")')
    field = page.get_by_label("Search or enter a relative file path")
    field.fill("auth.py")
    field.press("Enter")
    page.click('button:text-is("Review changes")')
    page.wait_for_selector(".impactTree")
    assert "test_auth.py" in page.inner_text(".impactTree")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.click('button:text-is("Remove auth.py")')
    assert page.get_by_role("button", name="Review changes").is_disabled()
