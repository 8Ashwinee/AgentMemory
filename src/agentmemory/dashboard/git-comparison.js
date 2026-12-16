async function showGitComparison(host) {
  host.textContent = "Comparing saved scans…";
  try {
    const data = await api("git/compare", {});
    host.replaceChildren(element("h2","Changes since the previous scan"));
    if (data.message) return host.append(element("p", data.message));
    host.append(element("p", "Previous scan " + data.previous.slice(0,10) +
      " → Current scan " + data.current.slice(0,10), "meta"));
    if (data.state === "partial") host.append(element("p","Incomplete coverage. " + data.gaps.join(" · ")));
    if (!data.items.length) return host.append(element("p","No differences in the saved findings."));
    if (data.affected_decision_ids.length) host.append(element("p","Decisions with changed evidence paths · " +
      data.affected_decision_ids.map(id => "#" + id).join(", ")));
    const filter = element("select");
    filter.setAttribute("aria-label", "Change type");
    filter.add(new Option("All changes", ""));
    for (const [state, count] of Object.entries(data.counts)) {
      filter.add(new Option(state.replaceAll("_", " ") + " (" + count + ")", state));
    }
    const rows = element("div");
    function draw(limit = 40) {
      const matching = data.items.filter(i => !filter.value || filter.value === i.change);
      rows.replaceChildren();
      for (const item of matching.slice(0, limit)) {
        const row = element("div", "", "gitDelta");
        row.append(element("strong",item.change.replaceAll("_"," ") + " · " + item.title),
          element("p",[item.kind, item.path, item.other, item.commit.slice(0,10)].filter(Boolean).join(" · "), "meta"));
        rows.append(row);
      }
      if (matching.length > limit) rows.append(gitButton("Show more",()=>draw(limit + 40)));
    }
    filter.onchange = () => draw();
    host.append(filter, rows);
    draw();
  } catch { host.textContent = "Unable to compare. Refresh the current scan."; }
}
