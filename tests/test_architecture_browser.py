import json

from test_dashboard_browser import browser_page as browser_page
from test_git_discovery import commit


def _assert_edges_outside_node_boxes(page):
    result = page.evaluate("""() => {
      const svg = document.querySelector(".archGraph svg");
      if (!svg) return { ok: false, reason: "missing svg" };
      const rects = [...svg.querySelectorAll("rect.archNode")].map(r => ({
        node: r.getAttribute("data-node"),
        x: Number(r.getAttribute("x")),
        y: Number(r.getAttribute("y")),
        w: Number(r.getAttribute("width")),
        h: Number(r.getAttribute("height")),
      }));
      const inside = (px, py, box) =>
        px >= box.x && px <= box.x + box.w && py >= box.y && py <= box.y + box.h;
      const edges = [...svg.querySelectorAll(".archEdge")];
      const checked = [];
      for (const el of edges) {
        let sx, sy, ex, ey;
        if (el.tagName.toLowerCase() === "line") {
          sx = Number(el.getAttribute("x1"));
          sy = Number(el.getAttribute("y1"));
          ex = Number(el.getAttribute("x2"));
          ey = Number(el.getAttribute("y2"));
        } else {
          sx = Number(el.getAttribute("data-start-x"));
          sy = Number(el.getAttribute("data-start-y"));
          ex = Number(el.getAttribute("data-end-x"));
          ey = Number(el.getAttribute("data-end-y"));
        }
        const hitStart = rects.find(b => inside(sx, sy, b));
        const hitEnd = rects.find(b => inside(ex, ey, b));
        checked.push({
          tag: el.tagName.toLowerCase(),
          source: el.getAttribute("data-source"),
          target: el.getAttribute("data-target"),
          sx, sy, ex, ey,
          hitStart: hitStart?.node || null,
          hitEnd: hitEnd?.node || null,
        });
      }
      return { ok: true, rectCount: rects.length, edgeCount: edges.length, checked };
    }""")
    assert result["ok"], result
    assert result["edgeCount"] > 0, result
    for edge in result["checked"]:
        assert edge["hitStart"] is None, edge
        assert edge["hitEnd"] is None, edge


def test_architecture_ts_package_graph_arrows_and_budget_truncation(browser_page, tmp_path):
    page = browser_page
    # Two small TypeScript packages with zero module edges must render the package graph and arrows.
    (tmp_path / "package.json").write_text(
        '{"name":"root","workspaces":["apps/*","libs/*"]}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src").mkdir(parents=True)
    (tmp_path / "apps/web/package.json").write_text(
        '{"name":"web","main":"src/index.ts","dependencies":{"@org/ui":"workspace:*"}}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src/index.ts").write_text("export const web = 1;\n", encoding="utf-8")
    (tmp_path / "libs/ui/src").mkdir(parents=True)
    (tmp_path / "libs/ui/package.json").write_text(
        '{"name":"@org/ui","main":"src/button.ts"}', encoding="utf-8"
    )
    (tmp_path / "libs/ui/src/button.ts").write_text("export const button = 2;\n", encoding="utf-8")
    commit(tmp_path, "feat: two TS packages")

    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)

    graph = page.locator(".archGraph svg")
    graph.wait_for(timeout=20000)
    box = graph.bounding_box()
    assert box and box["width"] > 400
    _assert_edges_outside_node_boxes(page)
    assert page.locator('.archGraph svg line.archEdge[data-source="apps/web"][data-target="libs/ui"]').count() == 1

    # Simulate a budget-truncated architecture response with an omitted cycle; UI must not claim 0 cycles.
    def truncated_response(route):
        body = route.request.post_data_json or {}
        if body.get("mode") == "architecture":
            route.fulfill(
                status=200,
                content_type="application/json; charset=utf-8",
                body=json.dumps(
                    {
                        "state": "current",
                        "head": "a" * 40,
                        "commits": 1,
                        "gaps": [],
                        "warning": "Untrusted repository data.",
                        "packages": ["apps/web", "libs/ui"],
                        "has_cycles": True,
                        "omitted_cycles": 1,
                        "cycles_incomplete": True,
                        "cycle_truncation_reasons": ["byte_budget"],
                        "items": [],
                        "omitted": 5,
                    }
                ),
            )
        else:
            route.continue_()

    page.route("**/api/git/analysis", truncated_response)
    page.get_by_label("Architecture package").select_option("apps/web")
    page.wait_for_selector('.archCycles :text("incomplete")', timeout=15000)
    cycle_text = page.inner_text(".archCycles")
    assert "No directed dependency cycles" not in cycle_text
    assert "omitted by budget" in cycle_text
    assert "response byte budget" in cycle_text


def test_architecture_dashboard_cycles_desktop_and_mobile(browser_page, tmp_path):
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
    _assert_edges_outside_node_boxes(page)
    assert page.locator(".archGraph svg path.archEdgeCycle").count() == 2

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
