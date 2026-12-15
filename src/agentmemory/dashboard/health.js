const healthLabels = {
  integrity: "Database integrity", database: "Database access", records: "Active decisions",
  conflicts: "Conflicting decisions", evidence: "Git evidence", similarity: "Similar pairs",
  archive: "Archive suggestions", backups: "Project backups", plugins: "Plugins", coverage: "Scan coverage",
};
const healthStates = {
  healthy: "Healthy", needs_attention: "Needs attention", critical: "Critical",
  warning: "Review", info: "Info", unknown: "Unknown",
};

function healthCheck(check, decisions) {
  const row = element("details", "", "checkRow");
  const heading = element("summary");
  const label = healthLabels[check.code] || check.code.replace("rule:", "Rule / ");
  const title = element("span", label);
  const text = check.count && check.code !== "backups" ? check.count + " / " : "";
  const state = element("span", text + healthStates[check.severity], "status " + check.severity);
  heading.append(title, state);
  row.append(heading, element("p", check.message, "meta"));
  if (check.code === "backups") {
    if (check.latest) row.append(element("p", "Last copy — " + new Date(check.latest * 1000).toLocaleString()));
    const button = element("button", "Storage & backups");
    button.onclick = () => $("#storage").click();
    row.append(button);
  }
  if (check.code === "plugins" || check.code.startsWith("rule:")) {
    const button = element("button", "Manage plugins");
    button.onclick = () => $("#plugins").click();
    row.append(button);
  }
  for (const ids of check.examples) {
    const links = element("div", "", "finding");
    for (const id of ids) {
      const item = decisions.get(id);
      const link = element("button", "#" + id + (item ? "  " + item.title : "  Refresh memory"), "related");
      link.onclick = () => {
        if (item) inspect(item);
        else { dialog.close(); load(); }
      };
      links.append(link);
    }
    row.append(links);
  }
  if (check.examples.length && check.count > check.examples.length) {
    row.append(element("p", "Showing the first " + check.examples.length + " examples.", "meta"));
  }
  return row;
}

$("#health").onclick = async () => {
  openPanel("Memory health", false);
  const current = revision;
  detail.append(element("p", "Checking local records and backups…"));
  try {
    const report = await api("health");
    if (current !== revision) return;
    const summary = element("div", "", "healthSummary " + report.status);
    const label = element("div");
    label.append(element("strong", healthStates[report.status]),
      element("div", report.active + " active decisions", "meta"));
    const scan = element("button", "Run again");
    scan.onclick = $("#health").onclick;
    summary.append(label, scan);
    detail.replaceChildren(summary);
    const decisions = new Map((groups.Decisions || []).map(item => [item.id, item]));
    const order = ["critical", "warning", "unknown", "info", "healthy"];
    const checks = report.checks.sort((a,b) => order.indexOf(a.severity) - order.indexOf(b.severity));
    for (const check of checks) detail.append(healthCheck(check, decisions));
    if (["warning", "critical"].includes(checks[0].severity)) detail.querySelector("details").open = true;
    detail.append(element("p", "Read-only scan. Open a check to review its findings.", "meta"));
  } catch (error) {
    if (current === revision) detail.replaceChildren(element("p", error.message));
  }
};
